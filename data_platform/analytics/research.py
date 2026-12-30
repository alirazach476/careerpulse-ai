"""Statistical answers to the eight research questions. Usage: python -m data_platform.analytics.research

Every number is calculated from the warehouse and written to reports/research/findings.json, which the API serves.
Ads of one employer are alike, so pay questions use errors grouped by employer and are repeated on one middle value per employer.
"""
from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.oneway import anova_oneway
from statsmodels.stats.proportion import proportion_confint

from data_platform.warehouse.load import connect

OUT = Path(__file__).resolve().parents[2] / "reports/research/findings.json"
SEED, BOOT = 20261227, 2000
COVERAGE = "These are ads we collected, not the whole job market."
CORRELATION = "A link between two things does not show that one causes the other."


def lower_field(name: str) -> str:
    """Field name for the middle of a sentence; AI and IT keep their capitals."""
    return " ".join(w if w in ("AI", "IT") else w.lower() for w in name.split())


def query(sql: str, args: tuple = ()) -> pd.DataFrame:
    with connect() as c:
        cur = c.execute(sql, args)
        return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])


# ---- measures -------------------------------------------------------------------------------------------------------
def cliffs_delta(a: np.ndarray, b: np.ndarray) -> float:
    """-1 to 1: chance that a value of a is above one of b, minus the chance that it is below"""
    u = stats.mannwhitneyu(a, b).statistic
    return float(2 * u / (len(a) * len(b)) - 1)


def epsilon_squared(h: float, n: int) -> float:
    """effect size of Kruskal-Wallis, 0 (groups alike) to 1"""
    return float(h / (n - 1))


def cramers_v(table: np.ndarray) -> tuple[float, float, float]:
    chi2, p, _, _ = stats.chi2_contingency(table)
    return float(np.sqrt(chi2 / (table.sum() * (min(table.shape) - 1)))), float(chi2), float(p)


def employer_bootstrap(df: pd.DataFrame, fn: Callable[[pd.DataFrame], float], n: int = BOOT) -> tuple[float, float]:
    """95% interval that draws whole employers, not single ads"""
    rng, groups = np.random.default_rng(SEED), [g.to_numpy() for _, g in df.reset_index(drop=True).groupby("employer_key").apply(lambda g: pd.Series(g.index), include_groups=False).groupby(level=0)]
    out = [fn(df.iloc[np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])]) for _ in range(n)]
    return tuple(float(x) for x in np.nanpercentile(out, [2.5, 97.5]))


def money(x: float) -> str:
    return f"{'-' if x < 0 else ''}${abs(x):,.0f}"


# ---- questions ------------------------------------------------------------------------------------------------------
def us_pay() -> pd.DataFrame:
    d = query("""SELECT ad_key, employer_key, city, job_field, job_level, work_mode, yearly::float8 AS yearly FROM marts.mart_pay_ads
                 WHERE is_plausible AND country = 'United States' AND currency = 'USD'""")
    d["log_pay"] = np.log(d.yearly)
    return d


def pay_by_city(d: pd.DataFrame) -> dict:
    g = d.dropna(subset=["city"]).groupby("city").agg(ads=("yearly", "size"), employers=("employer_key", "nunique"))
    keep = g[(g.ads >= 50) & (g.employers >= 15)].index
    x = d[d.city.isin(keep)]
    parts = [v.yearly.to_numpy() for _, v in x.groupby("city")]
    kw, spread = stats.kruskal(*parts), stats.levene(*parts)
    welch = anova_oneway([v.log_pay.to_numpy() for _, v in x.groupby("city")], use_var="unequal")
    one = x.groupby(["city", "employer_key"], as_index=False).yearly.median()
    kw1 = stats.kruskal(*[v.yearly.to_numpy() for _, v in one.groupby("city")])
    rows, ps = [], []
    for city, v in x.groupby("city"):
        rest = x[x.city != city]
        lo, hi = employer_bootstrap(v, lambda s: s.yearly.median(), 500)
        ps.append(stats.mannwhitneyu(v.yearly, rest.yearly).pvalue)
        rows.append(dict(city=city, ads=len(v), employers=v.employer_key.nunique(), median=v.yearly.median(), low=lo, high=hi,
                         delta=cliffs_delta(v.yearly.to_numpy(), rest.yearly.to_numpy())))
    for r, p in zip(rows, multipletests(ps, method="fdr_bh")[1], strict=True):
        r["p_adjusted"] = float(p)
    rows.sort(key=lambda r: -r["median"])
    e, e1 = epsilon_squared(kw.statistic, len(x)), epsilon_squared(kw1.statistic, len(one))
    clear = kw1.pvalue < 0.05
    return dict(
        id="pay_by_city", question="Does stated pay differ between cities?",
        answer=(f"Yes, across {len(rows)} US cities. " if clear else "Not clearly once each employer counts once. ")
        + f"{rows[0]['city']} has the highest middle pay (${rows[0]['median']:,.0f} a year) and {rows[-1]['city']} the lowest (${rows[-1]['median']:,.0f}). "
        + f"City explains about {e1:.0%} of the differences in rank between employers.",
        method="Kruskal-Wallis, because pay is skewed and spread differs by city. Checked with Welch ANOVA on log pay and with one value per employer.",
        n=len(x), stats=dict(kruskal_h=kw.statistic, p=kw.pvalue, epsilon_squared=e, levene_p=spread.pvalue, welch_f=welch.statistic, welch_p=welch.pvalue,
                             employer_level_h=kw1.statistic, employer_level_p=kw1.pvalue, employer_level_epsilon_squared=e1, employer_level_n=len(one)),
        chart=dict(kind="interval", label="city", value="median", low="low", high="high", unit="USD a year"), rows=rows,
        limits=["US ads with stated yearly or hourly pay in dollars only.", "Cities differ in the kinds of jobs collected, so this is not the same job compared across cities.", COVERAGE])


def pay_remote(d: pd.DataFrame) -> dict:
    a, b = d[d.work_mode == "Remote"], d[d.work_mode == "Not stated"]
    x = d[d.work_mode.isin(["Remote", "Not stated"])].assign(remote=lambda v: (v.work_mode == "Remote").astype(int))
    mw, delta = stats.mannwhitneyu(a.yearly, b.yearly), cliffs_delta(a.yearly.to_numpy(), b.yearly.to_numpy())
    raw = a.yearly.median() - b.yearly.median()
    lo, hi = employer_bootstrap(x[["employer_key", "remote", "yearly"]], lambda s: s.yearly[s.remote == 1].median() - s.yearly[s.remote == 0].median(), 1000)
    m = smf.ols("log_pay ~ remote + C(job_level) + C(job_field)", x).fit(cov_type="cluster", cov_kwds={"groups": x.employer_key})
    eff, (l2, h2), p = np.expm1(m.params["remote"]), np.expm1(m.conf_int().loc["remote"]), m.pvalues["remote"]
    rows = [dict(work_mode=n, ads=len(v), employers=v.employer_key.nunique(), q1=v.yearly.quantile(0.25), median=v.yearly.median(), q3=v.yearly.quantile(0.75))
            for n, v in (("Says remote", a), ("Does not say", b))]
    verdict = (f"After allowing for job field and level, remote ads state {abs(eff):.0%} {'more' if eff > 0 else 'less'} pay (95% range {l2:+.0%} to {h2:+.0%})."
               if p < 0.05 else f"After allowing for job field and level, the difference is not clear ({eff:+.0%}, 95% range {l2:+.0%} to {h2:+.0%}).")
    return dict(
        id="pay_remote", question="Do remote jobs state different pay?",
        answer=f"The middle pay of remote ads is ${abs(raw):,.0f} a year {'higher' if raw > 0 else 'lower'} (95% range {money(lo)} to {money(hi)}). " + verdict,
        method="Mann-Whitney U with Cliff's delta, an interval that redraws whole employers, and a regression on log pay with field and level (errors grouped by employer).",
        n=len(x), stats=dict(mann_whitney_p=mw.pvalue, cliffs_delta=delta, median_difference=raw, difference_low=lo, difference_high=hi,
                             adjusted_effect=eff, adjusted_low=l2, adjusted_high=h2, adjusted_p=p, r_squared=m.rsquared),
        chart=dict(kind="range", label="work_mode", value="median", low="q1", high="q3", unit="USD a year"), rows=rows,
        limits=["Remote is known only when the title or place says it, so some remote jobs sit in the other group.", CORRELATION, COVERAGE])


def pay_skills(d: pd.DataFrame) -> dict:
    s = query("""SELECT p.ad_key, d.name AS skill FROM marts.mart_pay_ads p JOIN wh.bridge_ad_skill b USING (ad_key) JOIN wh.dim_skill d USING (skill_key)
                 WHERE p.is_plausible AND p.country = 'United States' AND p.currency = 'USD' AND b.origin = 'stated'
                   AND d.skill_norm NOT IN ('ai','artificial intelligence','recruitment','recruiting','talent acquisition')""")
    x = d[d.ad_key.isin(s.ad_key)].reset_index(drop=True)
    n = s.merge(x[["ad_key", "employer_key"]]).groupby("skill").agg(ads=("ad_key", "nunique"), employers=("employer_key", "nunique"))
    top = n[(n.ads >= 100) & (n.employers >= 30)].sort_values("ads", ascending=False).head(40).index.tolist()
    m = s[s.skill.isin(top)].assign(v=1.0).pivot_table(index="ad_key", columns="skill", values="v", fill_value=0.0).reindex(x.ad_key, fill_value=0.0)[top]
    m.columns = [f"s{i}" for i in range(len(top))]
    design = sm.add_constant(pd.concat([m.reset_index(drop=True), pd.get_dummies(x[["job_level", "job_field"]], drop_first=True, dtype=float)], axis=1))
    fit = sm.OLS(x.log_pay, design).fit(cov_type="cluster", cov_kwds={"groups": x.employer_key})
    med = sm.QuantReg(x.log_pay, design).fit(q=0.5, max_iter=2000)
    adj = multipletests([fit.pvalues[c] for c in m.columns], method="fdr_bh")[1]
    ci = fit.conf_int()
    rows = [dict(skill=k, ads=int(n.ads[k]), employers=int(n.employers[k]), effect=float(np.expm1(fit.params[c])), low=float(np.expm1(ci.loc[c, 0])),
                 high=float(np.expm1(ci.loc[c, 1])), p_adjusted=float(p), median_effect=float(np.expm1(med.params[c])))
            for k, c, p in zip(top, m.columns, adj, strict=True)]
    rows.sort(key=lambda r: -r["effect"])
    sure = [r for r in rows if r["p_adjusted"] < 0.05]
    up, down = [r for r in sure if r["effect"] > 0], [r for r in sure if r["effect"] < 0][::-1]

    def names(v: list[dict]) -> str:
        return ", ".join(f"{r['skill']} ({r['effect']:+.0%})" for r in v[:4])
    return dict(
        id="pay_skills", question="Which skills go with higher stated pay, at the same level and in the same field?",
        answer=(f"Linked with higher pay: {names(up)}. " if up else "No skill is clearly linked with higher pay. ") + (f"Linked with lower pay: {names(down)}." if down else ""),
        method=f"Regression of log pay on {len(top)} skills, level and job field together, errors grouped by employer, Benjamini-Hochberg correction. Middle-value regression as a check.",
        n=len(x), stats=dict(r_squared=fit.rsquared, skills_tested=len(top), clear_after_correction=len(sure),
                             same_direction_in_median_model=sum(np.sign(r["effect"]) == np.sign(r["median_effect"]) for r in sure)),
        chart=dict(kind="effect", label="skill", value="effect", low="low", high="high", unit="difference in pay"), rows=rows,
        limits=["Skills are found by keyword in the ad.", "Years of experience are not known, so level from the title stands in for it.", CORRELATION, COVERAGE])


def field_and_level() -> dict:
    d = query("SELECT job_field, job_level, sum(ads)::int AS ads FROM marts.mart_ad_cube WHERE job_field NOT IN ('Not classified', 'Management and consulting') GROUP BY 1, 2")
    t = d.pivot(index="job_field", columns="job_level", values="ads").fillna(0)
    v, chi2, p = cramers_v(t.to_numpy())
    high = t[["Senior", "Manager or lead", "Director or executive"]].sum(axis=1) / t.sum(axis=1)
    rows = [dict(job_field=k, ads=int(t.loc[k].sum()), senior_or_above=float(high[k]), **{c: float(t.loc[k, c] / t.loc[k].sum()) for c in t.columns}) for k in high.sort_values(ascending=False).index]
    return dict(
        id="field_and_level", question="Do job fields ask for different levels?",
        answer=f"Yes. {rows[0]['senior_or_above']:.0%} of {lower_field(rows[0]['job_field'])} titles are senior, manager or director level, against {rows[-1]['senior_or_above']:.0%} in {lower_field(rows[-1]['job_field'])}.",
        method="Chi-square test of field against level, with Cramer's V for the size of the link.", n=int(t.to_numpy().sum()), stats=dict(chi_square=chi2, p=p, cramers_v=v),
        chart=dict(kind="share", label="job_field", value="senior_or_above", unit="share of ads"), rows=rows,
        limits=["Management and consulting is left out, because that field is recognised by the word manager itself.", "No source states the industry, so job field from the title is used instead.", "Most titles do not say a level; those count as 'not stated'.",
                "With this many ads any difference passes the test, so read the size and not the p-value.", COVERAGE])


def ai_over_time() -> dict:
    d = query("""SELECT posted_month, country, sum(ads)::int AS ads, sum(ads) FILTER (WHERE is_ai_title)::int AS ai FROM marts.mart_ad_cube
                 WHERE posted_month >= '2026-01-01' AND posted_month < '2026-12-01' GROUP BY 1, 2""").fillna(0)
    big = d.groupby("country").agg(ads=("ads", "sum"), low=("ads", "min"), months=("ads", "size"), ai=("ai", "sum"))
    d = d[d.country.isin(big[(big.months == 11) & (big.low >= 50) & (big.ai >= 50)].index)].copy()
    d["month"] = pd.to_datetime(d.posted_month).dt.month - 1
    fit = smf.glm("ai + rest ~ month + C(country)", d.assign(rest=d.ads - d.ai), family=sm.families.Binomial()).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d.country)[0]})
    odds, (lo, hi), p = float(np.exp(fit.params["month"])), np.exp(fit.conf_int().loc["month"]), float(fit.pvalues["month"])
    m = d.groupby("posted_month")[["ads", "ai"]].sum()
    ci = proportion_confint(m.ai, m.ads, method="wilson")
    rows = [dict(month=str(k), ads=int(r.ads), ai=int(r.ai), share=float(r.ai / r.ads), low=float(a), high=float(b)) for (k, r), a, b in zip(m.iterrows(), *ci, strict=True)]
    peak = max(rows, key=lambda r: r["share"])
    return dict(
        id="ai_over_time", question="Are AI jobs a growing share of ads?",
        answer=f"Our data cannot settle this. Among ads we could still see, the share with AI in the title was {rows[0]['share']:.1%} for January, {peak['share']:.1%} at its highest "
        f"({pd.Timestamp(peak['month']):%B}) and {rows[-1]['share']:.1%} for November. Most older ads are already gone, so this line mixes hiring with how long ads stay online.",
        method=f"Logistic regression on month and country for {d.country.nunique()} countries with ads in all 11 months, errors grouped by country. December is left out because it is not over.",
        n=int(d.ads.sum()), stats=dict(odds_ratio_per_month=odds, low=float(lo), high=float(hi), p=p, countries=int(d.country.nunique())),
        chart=dict(kind="line", label="month", value="share", low="low", high="high", unit="share of ads"), rows=rows,
        limits=["Older ads are mostly the ones that stayed online. If AI jobs stay open longer or shorter than others, that alone can move this line.", "This cannot show growth in hiring.", COVERAGE])


def skill_pairs() -> dict:
    d = query("""SELECT job_field, skill_a, skill_b, together, ads_a, ads_b, base_ads, lift::float8 AS lift FROM marts.mart_skill_pairs
                 WHERE job_field <> 'Not classified' ORDER BY together DESC""")
    d = d[~d.apply(lambda r: r.skill_a.lower() in r.skill_b.lower() or r.skill_b.lower() in r.skill_a.lower(), axis=1)]
    rows = d.groupby("job_field").head(5).to_dict("records")
    top = d.iloc[0]
    it = d[d.job_field == "Software and IT"].iloc[0]
    return dict(
        id="skill_pairs", question="Which skills are asked for together?",
        answer=f"The most common pair is {top.skill_a} with {top.skill_b} in {lower_field(top.job_field)} ({top.together:,} ads). In software and IT it is {it.skill_a} with {it.skill_b} "
               f"({it.together:,} ads, {it.lift:.1f} times more often than chance).",
        method="Count of ads that contain both skills. Lift compares it with the count expected if the skills were unrelated. Pairs in under 100 ads are left out.",
        n=int(d.groupby("job_field").base_ads.first().sum()), stats=dict(pairs=len(d)), chart=dict(kind="pairs", label="skill_a", value="together", unit="ads"), rows=rows,
        limits=["Skills are found by keyword in the ad.", COVERAGE])


def entry_level() -> dict:
    d = query("""SELECT job_field, sum(ads)::int AS ads, coalesce(sum(ads) FILTER (WHERE job_level IN ('Intern or trainee', 'Entry level')), 0)::int AS entry
                 FROM marts.mart_ad_cube WHERE job_field <> 'Not classified' GROUP BY 1""")
    d["share"] = d.entry / d.ads
    d["low"], d["high"] = proportion_confint(d.entry, d.ads, method="wilson")
    rows = d.sort_values("share", ascending=False).to_dict("records")
    return dict(
        id="entry_level", question="Which fields are most open to beginners?",
        answer=f"{rows[0]['job_field']} ({rows[0]['share']:.1%} of titles say intern, trainee, junior or entry level), then {lower_field(rows[1]['job_field'])} ({rows[1]['share']:.1%}) "
               f"and {lower_field(rows[2]['job_field'])} ({rows[2]['share']:.1%}). Lowest: {lower_field(rows[-1]['job_field'])} ({rows[-1]['share']:.1%}).",
        method="Share of titles with a beginner word, with Wilson 95% intervals.", n=int(d.ads.sum()), stats=dict(overall_share=float(d.entry.sum() / d.ads.sum())),
        chart=dict(kind="interval", label="job_field", value="share", low="low", high="high", unit="share of ads"), rows=rows,
        limits=["Only titles that say it are counted. Many beginner jobs do not, so the real share is higher.", COVERAGE])


def pay_disclosure() -> dict:
    d = query("SELECT country, sum(ads)::int AS ads, sum(ads_with_pay)::int AS paid FROM marts.mart_ad_cube WHERE country <> 'Not stated' GROUP BY 1 HAVING sum(ads) >= 1000")
    f = query("SELECT job_field, sum(ads)::int AS ads, sum(ads_with_pay)::int AS paid FROM marts.mart_ad_cube WHERE job_field <> 'Not classified' GROUP BY 1")
    e = query("SELECT sum(ads)::int AS ads, sum(ads_with_pay)::int AS paid FROM marts.mart_employer_cube GROUP BY employer_key HAVING sum(ads) >= 20")
    v, chi2, p = cramers_v(np.array([d.paid, d.ads - d.paid]))
    vf, _, _ = cramers_v(np.array([f.paid, f.ads - f.paid]))
    d["share"] = d.paid / d.ads
    d["low"], d["high"] = proportion_confint(d.paid, d.ads, method="wilson")
    rows = d.sort_values("share", ascending=False).to_dict("records")
    never = float((e.paid == 0).mean())
    return dict(
        id="pay_disclosure", question="Who says what a job pays?",
        answer=f"Only {d.paid.sum() / d.ads.sum():.1%} of ads carry pay we could read. {rows[0]['country']} leads with {rows[0]['share']:.0%}. {never:.0%} of the {len(e):,} employers with 20 or more ads never state it. "
               f"Country matters more than job field (Cramer's V {v:.2f} against {vf:.2f}).",
        method="Chi-square test and Cramer's V for country and for job field, Wilson 95% intervals.", n=int(d.ads.sum()),
        stats=dict(chi_square_country=chi2, p_country=p, cramers_v_country=v, cramers_v_field=vf, employers=len(e), employers_never=never),
        chart=dict(kind="interval", label="country", value="share", low="low", high="high", unit="share of ads"), rows=rows,
        limits=["Pay written only inside a long description may be missed, so real shares are higher.", "The way a source publishes its ads affects this as much as the country does.", COVERAGE])


def clean(x):  # noqa: ANN001, ANN201  numbers that JSON can hold
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [clean(v) for v in x]
    if isinstance(x, np.generic):
        x = x.item()
    return None if isinstance(x, float) and not np.isfinite(x) else x


def run() -> dict:
    d = us_pay()
    done = [pay_by_city(d), pay_remote(d), pay_skills(d), field_and_level(), ai_over_time(), skill_pairs(), entry_level(), pay_disclosure()]
    return clean(dict(made_at=datetime.now(UTC).isoformat(timespec="seconds"), seed=SEED, findings=done))


def main() -> None:
    t0, r = time.time(), run()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(r, ensure_ascii=False, indent=1, allow_nan=False), "utf-8")
    for f in r["findings"]:
        print(f"\n{f['question']}  (n={f['n']:,})\n  {f['answer']}\n  {({k: round(v, 4) if isinstance(v, float) else v for k, v in f['stats'].items()})}")
    print("\ndone in", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
