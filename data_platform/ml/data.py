"""Data sets for the models. Every set is built from the warehouse tables and keeps the rules from the earlier phases:
only real ads, only employer-written text (never AI-written), repeats from Phase 4 counted once."""
from __future__ import annotations

import numpy as np
import pandas as pd

from data_platform.warehouse.load import connect

PAY_SQL = """
SELECT a.ad_key, a.employer_key, a.country, a.city, f.location_raw, a.job_field, a.job_level, a.work_mode, a.yearly::float8 AS yearly,
       t.code AS employment_type, f.title, f.posted_date, tr.role_key, d.group_id, d.family_id, coalesce(d.is_kept, true) AS is_kept
FROM marts.mart_pay_ads a JOIN wh.fact_job_ads f USING (ad_key) JOIN wh.dim_employment_type t ON t.type_key = f.employment_type_key
LEFT JOIN nlp.title_role tr ON tr.title = f.title LEFT JOIN nlp.dup d ON d.ad_key = a.ad_key
WHERE a.is_plausible AND a.currency = 'USD' AND a.country = 'United States' AND f.text_origin = 'employer' AND NOT a.is_ai_title
"""


STATES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
          "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
          "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska",
          "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio",
          "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
          "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
_NAMES = sorted(STATES.values(), key=len, reverse=True)


def us_state(location: str | None) -> str:
    """US state name from free text such as 'El Segundo, CA' or 'Philadelphia, Pennsylvania'; 'unknown' when none is named."""
    import re
    t = location or ""
    for part in reversed([x.strip() for x in re.split(r"[,|;]", t)]):
        if part.upper() in STATES:
            return STATES[part.upper()]
        for n in _NAMES:
            if part.lower().startswith(n.lower()) and (len(part) == len(n) or not part[len(n)].isalpha()):
                return n
    m = re.search(r"\b([A-Z]{2})\b", t)
    return STATES.get(m.group(1), "unknown") if m else "unknown"


def pay_ads() -> pd.DataFrame:
    """US ads with stated pay in USD (made yearly, midpoint of the range). Repeats from Phase 4 are counted once."""
    with connect() as c:
        df = pd.DataFrame(c.execute(PAY_SQL).fetchall(), columns=[d.name for d in c.execute(PAY_SQL + " LIMIT 0").description])
    df = df[df.is_kept].drop(columns="is_kept").reset_index(drop=True)
    df["us_state"] = df.location_raw.map(us_state)
    return df


def skills_for(ad_keys, min_conf: float = 0.6) -> pd.DataFrame:
    """ad_key, skill name for skills read with confidence >= min_conf (boilerplate-prone skills left out)."""
    with connect() as c:
        rows = c.execute("""SELECT s.ad_key, k.name FROM nlp.ad_skill s JOIN nlp.skill k USING (skill_id)
                            WHERE s.ad_key = ANY(%s) AND s.confidence >= %s AND NOT k.often_boilerplate""", (list(map(int, ad_keys)), min_conf)).fetchall()
    return pd.DataFrame(rows, columns=["ad_key", "skill"])


def role_vectors(role_keys) -> dict[str, np.ndarray]:
    with connect() as c:
        rows = c.execute("SELECT role_key, embedding::text FROM nlp.role_embedding WHERE role_key = ANY(%s)", (list(set(role_keys)),)).fetchall()
    import json
    return {k: np.array(json.loads(v), dtype=np.float32) for k, v in rows}


def group_split(groups: pd.Series, seed: int, fractions=(0.7, 0.15, 0.15)) -> np.ndarray:
    """0 = train, 1 = validation, 2 = test. Whole groups go to one side (new employers in the test set)."""
    rng = np.random.default_rng(seed)
    ug = groups.unique(); rng.shuffle(ug)
    cut = np.cumsum([int(len(ug) * f) for f in fractions[:-1]])
    side = {g: int(np.searchsorted(cut, i, side="right")) for i, g in enumerate(ug)}
    return groups.map(side).to_numpy()


def classification_set(frac: float = 0.25, seed: int = 7, max_chars: int = 3000) -> pd.DataFrame:
    """Employer-written ads with the title-rule labels from Phase 3 and the description (title text removed from it).
    One row per repeat group (Phase 4); a random share of every file. Columns: ad_hash, ad_key, employer (company_norm), title, text, job_field, job_level."""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    with connect() as c:
        keys = pd.DataFrame(c.execute("""SELECT f.ad_hash, f.ad_key, tf.job_field, tf.job_level FROM wh.fact_job_ads f JOIN wh.title_features tf USING (title)
                  LEFT JOIN nlp.dup d ON d.ad_key = f.ad_key WHERE f.record_type <> 'ai_profile' AND f.text_origin = 'employer' AND coalesce(d.is_kept, true)""").fetchall(),
                            columns=["ad_hash", "ad_key", "job_field", "job_level"]).drop_duplicates("ad_hash")
    frames = []
    for f in sorted((root / "data/silver_master").glob("*/ads-*.parquet")):
        d = pd.read_parquet(f, columns=["ad_hash", "company_norm", "title", "description", "record_type", "text_origin"])
        d = d[(d.record_type != "ai_profile") & (d.text_origin == "employer") & d.description.notna()].sample(frac=frac, random_state=seed)
        frames.append(d[["ad_hash", "company_norm", "title", "description"]])
    d = pd.concat(frames, ignore_index=True).drop_duplicates("ad_hash").merge(keys, on="ad_hash")
    def strip(row):
        t = row.description[:max_chars * 2]
        if row.title:
            t = re.sub(re.escape(row.title), " ", t, flags=re.I)
        return t[:max_chars]
    d["text"] = [strip(r) for r in d.itertuples()]
    return d.drop(columns="description").rename(columns={"company_norm": "employer"})
