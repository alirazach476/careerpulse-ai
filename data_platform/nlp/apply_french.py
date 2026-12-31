"""Re-reads the French ads with the French-aware reader and replaces their rows in nlp.ad_skill and nlp.ad_text (Phase 10).
Usage: python -m data_platform.nlp.apply_french        Only ads the language check calls French are touched; the old rows are kept in nlp.ad_skill_fr_backup (undo: python -m data_platform.nlp.apply_french --undo).
After this, rebuild what reads nlp.ad_skill: the dbt report tables, career paths and the graph."""
from __future__ import annotations

import sys

from data_platform.nlp import french as Fr
from data_platform.nlp import text as T
from data_platform.nlp.evaluate_french import texts
from data_platform.nlp.load import copy
from data_platform.warehouse.load import connect


def main() -> None:
    with connect() as c:
        if "--undo" in sys.argv:
            c.execute("DELETE FROM nlp.ad_skill WHERE ad_key IN (SELECT DISTINCT ad_key FROM nlp.ad_skill_fr_backup UNION SELECT ad_key FROM nlp.ad_text_fr_backup)")
            c.execute("INSERT INTO nlp.ad_skill SELECT * FROM nlp.ad_skill_fr_backup")
            c.execute("UPDATE nlp.ad_text t SET skills = b.skills, skills_conf = b.skills_conf FROM nlp.ad_text_fr_backup b WHERE b.ad_key = t.ad_key")
            c.commit()
            print("restored")
            return
        h = dict(c.execute("SELECT ad_hash, ad_key FROM wh.fact_job_ads WHERE record_type <> 'ai_profile'").fetchall())
        fr_keys = {r[0] for r in c.execute("SELECT ad_key FROM nlp.ad_text WHERE language = 'fr'").fetchall()}
        rows, texts_n = [], []
        for ad_hash, t in texts(countries=("",)):   # every dataset; only ads already tagged French are used
            k = h.get(ad_hash)
            if k is None or k not in fr_keys or T.language(t) != "fr":
                continue
            res = Fr.extract_french(t)
            texts_n.append((k, len(res.found), sum(f.confidence >= 0.6 for f in res.found)))
            rows += [(k, f.skill_id, f.level, f.confidence, f.start, f.end, f.surface[:60], f.section, f.mentions) for f in res.found]
        keys = sorted({t[0] for t in texts_n})
        print(f"re-read {len(keys):,} French ads, {len(rows):,} skill rows", flush=True)
        c.execute("DROP TABLE IF EXISTS nlp.ad_skill_fr_backup; DROP TABLE IF EXISTS nlp.ad_text_fr_backup")
        c.execute("CREATE TABLE nlp.ad_skill_fr_backup AS SELECT * FROM nlp.ad_skill WHERE ad_key = ANY(%s)", (keys,))
        c.execute("CREATE TABLE nlp.ad_text_fr_backup AS SELECT ad_key, skills, skills_conf FROM nlp.ad_text WHERE ad_key = ANY(%s)", (keys,))
        c.execute("CREATE TEMP TABLE _fs (LIKE nlp.ad_skill)")
        c.execute("CREATE TEMP TABLE _ft (ad_key bigint, skills smallint, skills_conf smallint)")
        copy(c, "_fs", ["ad_key", "skill_id", "level", "confidence", "span_start", "span_end", "surface", "section", "mentions"], rows)
        copy(c, "_ft", ["ad_key", "skills", "skills_conf"], texts_n)
        c.execute("DELETE FROM nlp.ad_skill WHERE ad_key = ANY(%s)", (keys,))
        c.execute("INSERT INTO nlp.ad_skill SELECT DISTINCT ON (ad_key, skill_id) * FROM _fs ORDER BY ad_key, skill_id, confidence DESC")
        c.execute("UPDATE nlp.ad_text t SET skills = f.skills, skills_conf = f.skills_conf FROM _ft f WHERE f.ad_key = t.ad_key")
        c.commit()
        print("done; old rows kept in nlp.ad_skill_fr_backup and nlp.ad_text_fr_backup", flush=True)


if __name__ == "__main__":
    main()
