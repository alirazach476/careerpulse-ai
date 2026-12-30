"""Writes and runs the notebooks (Phase 3: two, Phase 4: one) from the warehouse. Usage: python scripts/build_notebooks.py"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
SETUP = '''import sys
from pathlib import Path
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "data_platform").exists())
sys.path[:0] = [str(ROOT)]
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from data_platform.analytics.research import query
pd.set_option("display.float_format", "{:,.3f}".format, "display.max_colwidth", 80)
BLUE, GREY = "#4F46E5", "#94a3b8"
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e5e7eb",
                     "axes.axisbelow": True, "font.size": 9, "axes.titlelocation": "left", "axes.titleweight": "bold"})
def bars(d, label, value, title, xlabel, pct=False):
    d = d.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 0.27 * len(d) + 1))
    ax.barh(d[label].astype(str), d[value], color=BLUE, height=0.65); ax.grid(axis="y", visible=False)
    ax.set_title(title); ax.set_xlabel(xlabel)
    ax.xaxis.set_major_formatter((lambda x, _: f"{x:.0%}") if pct else (lambda x, _: f"{x:,.0f}"))
    plt.show()'''
EDA = [
    ("md", "# What is in the job data\n\nEvery number comes from the warehouse when the notebook runs. It counts **advertisements we collected**, not the job market. AI-written role profiles are left out except in the first table.\n\n"
           "**Observed** means counted in the data. **Assumed** means a rule or guess of ours, and is marked so."),
    ("code", SETUP),
    ("md", "## 1. Size, and real against AI-written"),
    ("code", 'd = query("SELECT * FROM marts.mart_ads_by_dataset ORDER BY rows_total DESC")\nprint(d[["rows_total","ai_profiles","real_rows","real_ads_unique","real_ads_with_ai_text"]].sum().map("{:,.0f}".format).to_string())\nd.head(12)'),
    ("md", "**Observed:** AI-written profiles are kept apart and never counted as jobs. Many *real* ads have an AI-written description because the source gave none. Skills are therefore counted only from the ads' own text."),
    ("md", "## 2. Missing values by dataset"),
    ("code", '''q = query("SELECT * FROM marts.mart_ads_quality WHERE real_rows >= 5000 ORDER BY real_rows DESC")
cols = ["has_country","has_place","has_posted_date","has_employment_type","has_pay","has_link","text_from_ad"]
v = q[cols].astype(float).to_numpy()
fig, ax = plt.subplots(figsize=(8, 0.28 * len(q) + 1)); ax.grid(False)
im = ax.imshow(v, cmap="Blues", vmin=0, vmax=1, aspect="auto")
ax.set_xticks(range(len(cols)), [c.replace("_", " ") for c in cols], rotation=30, ha="right"); ax.set_yticks(range(len(q)), q.dataset)
for i in range(v.shape[0]):
    for j in range(v.shape[1]): ax.text(j, i, f"{v[i,j]:.0%}", ha="center", va="center", fontsize=7, color="white" if v[i,j] > .55 else "#111")
ax.set_title("Share of real ads that have each field"); plt.show()'''),
    ("md", "**Observed:** place is nearly always there. Pay and employment type depend on the source. That is a source bias: a country can look open about pay only because its portal publishes it."),
    ("md", "## 3. Exact duplicates"),
    ("code", 'query("SELECT count(*) AS real_rows, count(*) FILTER (WHERE NOT is_canonical) AS exact_duplicates, count(DISTINCT (employer_key, lower(title))) AS different_employer_and_title FROM intermediate.int_real_ads")'),
    ("md", "**Observed:** few exact duplicates are left. The third number shows how often one employer repeats one title, often in several towns. Those may be separate jobs, so they stay."),
    ("md", "## 4. Where the ads are"),
    ("code", 'c = query("SELECT country, real_ads, employers FROM marts.mart_ads_by_country ORDER BY real_ads DESC LIMIT 20")\nbars(c, "country", "real_ads", "Unique real ads by country", "ads")\nprint(f"The top 5 countries hold {c.real_ads.head(5).sum() / query(\'SELECT sum(real_ads) s FROM marts.mart_ads_by_country\').s[0]:.0%} of all ads")'),
    ("md", "**Coverage bias:** the list follows where we could collect with permission. It says nothing about which country hires most."),
    ("md", "## 5. When they were posted"),
    ("code", '''m = query("SELECT month, sum(real_ads)::int AS ads FROM marts.mart_ads_by_month WHERE month >= '2020-01-01' GROUP BY 1 ORDER BY 1")
fig, ax = plt.subplots(figsize=(8, 3)); ax.plot(pd.to_datetime(m.month), m.ads, color=BLUE, lw=2); ax.set_ylim(0); ax.yaxis.set_major_formatter(lambda x, _: f"{x:,.0f}")
ax.set_title("Unique real ads by month posted"); plt.show()'''),
    ("md", "**Observed:** a steep climb to late 2026. **This is not growth in hiring.** Closed ads disappear from company sites, so old months keep only the ads that stayed up. The bump in early 2021 is one US dataset. For the same reason seasons cannot be read from this data."),
    ("md", "## 6. Job fields and levels\n\n**Assumed:** both are read from the title by keyword rules (`data_platform/analytics/title_rules.py`). I read 150 random classified titles by eye and judged about 89% correct (16 wrong). Titles that match no rule are 'Not classified'."),
    ("code", 'f = query("SELECT job_field, sum(ads)::int AS ads FROM marts.mart_ad_cube GROUP BY 1 ORDER BY 2 DESC")\nbars(f, "job_field", "ads", "Unique real ads by job field", "ads")\nquery("SELECT job_level, sum(ads)::int AS ads, round(100.0 * sum(ads) / sum(sum(ads)) OVER (), 1)::float AS percent FROM marts.mart_ad_cube GROUP BY 1 ORDER BY 2 DESC")'),
    ("md", "## 7. Work mode and employment type"),
    ("code", 'display(query("SELECT work_mode, sum(ads)::int AS ads FROM marts.mart_ad_cube GROUP BY 1 ORDER BY 2 DESC"))\nquery("SELECT employment_type, count(*) AS ads FROM intermediate.int_ad_features GROUP BY 1 ORDER BY 2 DESC")'),
    ("md", "**Observed:** few titles or places say remote or hybrid. 'Not stated' does not mean on-site."),
    ("md", "## 8. How concentrated employers are"),
    ("code", '''e = query("SELECT real_ads FROM marts.mart_ad_employers ORDER BY 1 DESC").real_ads.to_numpy()
share = np.cumsum(e) / e.sum()
print(f"{len(e):,} employers | top 100 hold {share[99]:.0%} | top 1% hold {share[len(e)//100]:.0%} | {np.mean(e == 1):.0%} have a single ad")
fig, ax = plt.subplots(figsize=(8, 3)); ax.hist(e, bins=np.logspace(0, 4, 33), color=BLUE, rwidth=.92); ax.set_xscale("log"); ax.set_yscale("log")
ax.set_title("Employers by number of ads"); ax.set_xlabel("ads per employer (log scale)"); ax.set_ylabel("employers (log scale)"); plt.show()'''),
    ("md", "**Why it matters:** a few large employers can decide an average. The pay tests therefore group errors by employer."),
    ("md", "## 9. Stated pay"),
    ("code", '''p = query("SELECT currency, yearly::float8 AS yearly, is_plausible FROM marts.mart_pay_ads")
print(f"{len(p):,} ads with usable pay, {(~p.is_plausible).sum()} left out as typing errors")
display(p[p.is_plausible].groupby("currency").yearly.describe(percentiles=[.25,.5,.75]).sort_values("count", ascending=False).head(8))
u = p[p.is_plausible & (p.currency == "USD")].yearly
fig, ax = plt.subplots(1, 2, figsize=(9, 3))
ax[0].hist(u, bins=60, color=BLUE, rwidth=.92); ax[0].set_title("Yearly pay in USD"); ax[0].xaxis.set_major_formatter(lambda x, _: f"{x/1000:,.0f}K")
ax[1].hist(np.log10(u), bins=60, color=BLUE, rwidth=.92); ax[1].set_title("The same on a log scale"); ax[1].set_xlabel("log10 of yearly pay"); plt.show()
print("skew:", round(u.skew(), 2), "| skew of log pay:", round(np.log(u).skew(), 2))'''),
    ("md", "**Observed:** pay is skewed to the right, so middle values are used rather than averages, and the regressions use log pay. **Assumed:** hourly pay × 2,080 hours, daily × 260 days, weekly × 52, monthly × 12."),
    ("md", "## 10. Skills in the ads' own text"),
    ("code", 's = query("SELECT skill, bool_or(often_boilerplate) AS often_boilerplate, sum(ads)::int AS ads FROM marts.mart_skill_cube GROUP BY 1 ORDER BY 3 DESC LIMIT 28")\ndisplay(s[s.often_boilerplate])\nbars(s[~s.often_boilerplate].head(25), "skill", "ads", "Skills named in the most ads", "ads")'),
    ("md", "**Observed:** 'AI' and 'Recruitment' mostly come from standard paragraphs, such as statements about AI in hiring. They are flagged and left out of the chart."),
    ("md", "## 11. Length of descriptions"),
    ("code", '''l = query("SELECT f.text_origin, length(t.description) AS n FROM wh.fact_job_ads f JOIN wh.job_ad_texts t USING (ad_key) WHERE f.record_type <> 'ai_profile' AND mod(f.ad_key, 20) = 0")
l.groupby("text_origin").n.describe(percentiles=[.1,.5,.9])'''),
    ("md", "A one-in-twenty sample. AI-written descriptions are much shorter, which is a second reason not to mix them into skill counts."),
    ("md", "## What this data cannot show\n\n- **Growth or seasons:** old ads are only the survivors.\n- **Market size by country:** coverage follows permission.\n- **Industry, education, certificates and years of experience:** not stated in a usable form. Reading them from text is Phase 4."),
]
STATS = [
    ("md", "# Statistical analysis\n\nThe eight research questions of the project. The code is in `data_platform/analytics/research.py`. The dashboard shows the same results.\n\nEach answer gives sample size, effect size, 95% range and limits. With hundreds of thousands of ads almost any difference is 'significant', so **read the size of an effect, not its p-value**."),
    ("code", SETUP + "\nfrom data_platform.analytics import research as R\npay = R.us_pay()\nprint(f\"{len(pay):,} US ads with usable pay from {pay.employer_key.nunique():,} employers\")"),
    ("md", "## Checking assumptions before choosing tests"),
    ("code", '''from scipy import stats
s = pay.yearly.sample(2000, random_state=1)
print("Shapiro-Wilk, pay:     p =", f"{stats.shapiro(s).pvalue:.1e}"); print("Shapiro-Wilk, log pay: p =", f"{stats.shapiro(np.log(s)).pvalue:.1e}")
fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))
for a, v, t in ((ax[0], s, "Pay"), (ax[1], np.log(s), "Log pay")):
    stats.probplot(v, plot=a); a.set_title(t + " against a normal curve"); a.get_lines()[0].set(color=BLUE, markersize=3); a.get_lines()[1].set(color=GREY)
plt.show()'''),
    ("md", "Pay is not normal, so rank tests are used. Log pay is close enough for regression with robust errors at this sample size."),
    *[c for title, call in (("1. Pay by city", "R.pay_by_city(pay)"), ("2. Remote and pay", "R.pay_remote(pay)"), ("3. Skills and pay", "R.pay_skills(pay)"), ("4. Field and level", "R.field_and_level()"),
                            ("5. AI jobs over time", "R.ai_over_time()"), ("6. Skills asked for together", "R.skill_pairs()"), ("7. Beginner jobs", "R.entry_level()"), ("8. Who states pay", "R.pay_disclosure()"))
      for c in (("md", f"## {title}"), ("code", f'''r = R.clean({call})
print(r["question"], "\\n\\nANSWER:", r["answer"], "\\n\\nMETHOD:", r["method"], f"\\nSample: {{r['n']:,}}", "\\n\\nLIMITS:", *r["limits"])
display(pd.Series(r["stats"]).to_frame("value"))
pd.DataFrame(r["rows"]).head(25)'''))],
    ("md", "## Bayesian check: how sure are we about beginner shares?\n\nWith a flat prior, the share of beginner titles in each field follows a Beta distribution. This gives the chance that the top field really leads."),
    ("code", '''e = pd.DataFrame(R.clean(R.entry_level())["rows"]); rng = np.random.default_rng(R.SEED)
draws = rng.beta(e.entry.to_numpy() + 1, (e.ads - e.entry).to_numpy() + 1, size=(20000, len(e)))
e["chance_highest"] = np.bincount(draws.argmax(1), minlength=len(e)) / len(draws)
e[["job_field","ads","entry","share","chance_highest"]].head(6)'''),
    ("md", "This only covers chance in counting. It does not cover mistakes of the title rules, which are larger."),
]


NLP = [
    ("md", "# Reading the ad text (Phase 4)\n\nSkills, roles, meaning-vectors and repeated ads, all read from text the **employer wrote**. AI-written text is never read. "
           "Accuracy numbers come from ads labelled by hand by one reader (the assistant), so they are rough. **Observed** = counted; **Assumed** = a rule of ours."),
    ("code", SETUP + "\nimport json\nREPORTS = ROOT / 'reports/nlp'"),
    ("md", "## 1. How much text was read"),
    ("code", '''d = query("SELECT language, count(*) AS ads FROM nlp.ad_text GROUP BY 1 ORDER BY 2 DESC")
d["share"] = d.ads / d.ads.sum()
print(f"{d.ads.sum():,} ads with employer text were read")
d.head(8)'''),
    ("md", "**Observed:** the skill list is English. Ads in other languages get few skills (see section 3), so skill shares are most reliable for English-speaking countries."),
    ("md", "## 2. Skill reading: two methods, checked against hand labels"),
    ("code", '''e = json.loads((REPORTS / "skill_extraction_eval.json").read_text(encoding="utf-8"))
r = pd.DataFrame(e["results"]); r["set"] = r["set"].str.split(" ").str[0]
print(e["labels"]); print(e["sets"])
r[r.min_confidence == 0.6][["method", "set", "precision", "recall", "f1", "level_accuracy", "seconds"]]'''),
    ("code", '''p = r[r.min_confidence == 0.6].pivot(index="method", columns="set", values="f1")
ax = p.plot.bar(figsize=(5, 3), color=[BLUE, GREY], rot=0); ax.set_title("F1 score, confidence 0.6 or more"); ax.set_ylim(0, 1); plt.show()'''),
    ("md", "**Observed:** the dictionary method beats the spaCy rule method on ads it was not tuned on, and is much faster, so it reads the whole list. "
           "Set A was used while the skill list was built, so its numbers are too good; set B is the honest one. The test is small (19 ads, 56 labelled skills)."),
    ("md", "### Does the confidence mean anything?"),
    ("code", '''import importlib, sys
sys.path.append(str(ROOT / "scripts")); import eval_skills as ES
G, rows = ES.load("gold_b"), json.loads((ROOT / "data/nlp_eval/heldout_sample.json").read_text(encoding="utf-8"))
b = ES.score(ES.X.match_dictionary, G, rows)[0]["buckets"]
t = pd.DataFrame(b, columns=["confidence", "right"]); t["band"] = pd.cut(t.confidence, [0, 0.5, 0.6, 0.8, 1.01], right=False)
t.groupby("band", observed=True).right.agg(["size", "mean"]).rename(columns={"size": "skills", "mean": "share_right"})'''),
    ("md", "**Observed:** skills with low confidence are right far less often, so the dashboard uses 0.6 or more. Confidence is a rule-based score, not a probability."),
    ("md", "## 3. What the reading found"),
    ("code", '''q = query("""SELECT skill, category, sum(ads) AS ads, sum(ads) FILTER (WHERE level = 'required') AS required
                 FROM marts.mart_text_skill_cube WHERE state IN ('open','unknown') AND NOT often_boilerplate GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 20""")
q["required_share"] = q.required / q.ads
bars(q, "skill", "ads", "Most named skills, ads not known to be closed", "ads")
q'''),
    ("code", '''c = query("""SELECT category, sum(ads) AS skill_mentions, sum(ads) FILTER (WHERE level='required')::float / sum(ads) AS required_share,
                 sum(ads) FILTER (WHERE level='preferred')::float / sum(ads) AS preferred_share FROM marts.mart_text_skill_cube
                 WHERE state IN ('open','unknown') AND NOT often_boilerplate GROUP BY 1 ORDER BY 2 DESC""")
c'''),
    ("code", '''qq = query("SELECT dataset, ads_read, share_english, avg_skills_per_ad, share_without_skills FROM marts.mart_text_quality WHERE ads_read >= 5000 ORDER BY ads_read DESC LIMIT 14")
qq'''),
    ("md", "**Observed:** ads in Chinese or Korean (Taiwan, Korea data) yield almost no skills. That is a limit of the English skill list, not a finding about those jobs."),
    ("md", "## 4. Title normalisation"),
    ("code", '''t = pd.read_parquet(ROOT / "data/nlp/title_role.parquet"); r2 = pd.read_parquet(ROOT / "data/nlp/roles.parquet")
print(f"{len(t):,} different titles -> {t.role_key.nunique():,} role names; {int((t.role == '').sum()):,} titles left no role (brackets only)")
big = r2[r2.ads >= 5]; print(f"{len(big):,} roles with 5 or more ads cover {big.ads.sum() / r2.ads.sum():.0%} of ads")
r2.head(12)'''),
    ("md", "**Assumed:** a role is the title with level, place, codes and work-type words removed. Checked by hand on a random sample (see `reports/nlp/title_eval.json`). Level is kept as its own value."),
    ("md", "## 5. Meaning vectors (embeddings)"),
    ("code", '''ev = json.loads((REPORTS / "embedding_eval.json").read_text(encoding="utf-8")); ev'''),
    ("md", "**Observed:** among the 5 closest roles to a role, the share in the same job field is far above chance and above plain letter matching. The job field comes from the Phase 3 title rules, which the vectors never saw. Roles in other languages land next to their English twins."),
    ("md", "## 6. Repeated ads"),
    ("code", '''dd = json.loads((REPORTS / "dedup_eval.json").read_text(encoding="utf-8")); print(json.dumps(dd, indent=1)[:2500])'''),
    ("code", '''query("SELECT * FROM marts.mart_dup_summary ORDER BY ads_checked DESC LIMIT 12")'''),
    ("md", "**Observed:** the first version of the rule merged ads that differ only by level (Senior, II); it is shown in the history above. A repeat now needs the same employer, role, level words, place and almost the same text. "
           "The same post in other places is a *family* and is not merged."),
]


def make(path: Path, cells: list) -> str:
    nb = nbf.v4.new_notebook(cells=[(nbf.v4.new_markdown_cell if k == "md" else nbf.v4.new_code_cell)(s) for k, s in cells],
                             metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
    path.parent.mkdir(parents=True, exist_ok=True)
    NotebookClient(nb, timeout=300, kernel_name="python3", resources={"metadata": {"path": str(path.parent)}}).execute()
    nbf.write(nb, path)
    return f"{path.relative_to(ROOT)}: {len(cells)} cells ran without errors"


if __name__ == "__main__":
    jobs = [(ROOT / "notebooks/eda/01_data_exploration.ipynb", EDA), (ROOT / "notebooks/statistics/02_statistical_analysis.ipynb", STATS),
            (ROOT / "notebooks/nlp/03_text_reading.ipynb", NLP)]
    with ThreadPoolExecutor(3) as pool:
        for r in pool.map(lambda j: make(*j), jobs):
            print(r)
