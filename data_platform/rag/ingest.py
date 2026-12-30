"""Builds and updates the retrieval index. Run: python -m data_platform.rag.ingest [docs|reports|skills|employers|markets|ads|all]

Sources: platform documents and model cards (files), model reports (JSON files turned into text), skill / employer / country profiles (facts computed from the
warehouse tables, stamped with the date), and job ads (employer-written text only, repeats counted once). Nothing here is written by a language model.
Incremental: a document whose text hash is unchanged is skipped; a changed one gets a new version and new chunks; documents that no longer exist in the source are deleted.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import psycopg

from data_platform.nlp.taxonomy import SKILLS
from data_platform.rag import chunk as C
from data_platform.warehouse.load import connect

ROOT = Path(__file__).resolve().parents[2]
_model = None
PRE: dict[str, np.ndarray] = {}   # chunk hash -> vector, filled in batches by prefetch()


def embed(texts: list[str]) -> np.ndarray:
    global _model
    if _model is None:
        import torch
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2", device="cuda" if torch.cuda.is_available() else "cpu"); _model.max_seq_length = 256
    return _model.encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False).astype(np.float32)


def vec(v: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.5f}" for x in v) + "]"


def upsert(conn: psycopg.Connection, source: str, uri: str, title: str, chunks: list[tuple[str, str]], country: str | None = None, ad_key: int | None = None, meta: dict | None = None) -> str:
    """Returns 'new', 'changed', 'same' or 'empty'."""
    chunks = [(s, t) for s, t in chunks if t.strip()]
    if not chunks:
        return "empty"
    h = C.digest("\n".join(t for _, t in chunks))
    row = conn.execute("SELECT doc_id, content_hash, version FROM rag.document WHERE source = %s AND uri = %s", (source, uri)).fetchone()
    if row and row[1] == h:
        return "same"
    seen, uniq = set(), []
    for s, t in chunks:  # duplicate chunks inside one document are stored once
        d = C.digest(t)
        if d not in seen:
            seen.add(d); uniq.append((s, t, d))
    E = np.stack([PRE[d] if d in PRE else embed([t])[0] for _, t, d in uniq])
    if row:
        doc_id, version = row[0], row[2] + 1
        conn.execute("UPDATE rag.document SET title=%s, version=%s, content_hash=%s, country=%s, ad_key=%s, metadata=%s, ingested_at=now() WHERE doc_id=%s", (title, version, h, country, ad_key, json.dumps(meta or {}), doc_id))
        conn.execute("DELETE FROM rag.chunk WHERE doc_id = %s", (doc_id,))
        status = "changed"
    else:
        version = 1
        doc_id = conn.execute("INSERT INTO rag.document (source, uri, title, content_hash, country, ad_key, metadata) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING doc_id", (source, uri, title, h, country, ad_key, json.dumps(meta or {}))).fetchone()[0]
        status = "new"
    conn.execute("INSERT INTO rag.document_version (doc_id, version, content_hash) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", (doc_id, version, h))
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO rag.chunk (doc_id, ord, section, text, n_words, content_hash, embedding) VALUES (%s,%s,%s,%s,%s,%s,%s::halfvec)",
                        [(doc_id, i, s, t, C.words(t), d, vec(E[i])) for i, (s, t, d) in enumerate(uniq)])
    return status


def delete_missing(conn: psycopg.Connection, source: str, live: set[str]) -> int:
    """Deletion sync: documents of this source whose uri is no longer in the live set are removed with their chunks."""
    gone = [r[0] for r in conn.execute("SELECT uri FROM rag.document WHERE source = %s", (source,)).fetchall() if r[0] not in live]
    if gone:
        conn.execute("DELETE FROM rag.document WHERE source = %s AND uri = ANY(%s)", (source, gone))
    return len(gone)


def prefetch(conn: psycopg.Connection, batch: list) -> None:
    """Embeds, in one go, the chunks of the documents in this batch that are new or changed (the others are skipped later by their hash)."""
    PRE.clear(); texts: dict[str, str] = {}
    old = {(r[0], r[1]): r[2] for r in conn.execute("SELECT source, uri, content_hash FROM rag.document WHERE (source, uri) IN (SELECT * FROM unnest(%s::text[], %s::text[]))",
                                                      ([b[0] for b in batch], [b[1] for b in batch])).fetchall()}
    for source, uri, _title, chunks, _kw in batch:
        cs = [(s_, t_) for s_, t_ in chunks if t_.strip()]
        if cs and old.get((source, uri)) != C.digest("\n".join(t_ for _, t_ in cs)):
            for _, t_ in cs:
                texts[C.digest(t_)] = t_
    if texts:
        E = embed(list(texts.values()))
        PRE.update(zip(texts.keys(), E))


def run(name: str, items, conn, batch_size: int = 128) -> None:
    t0 = time.time(); n = {"new": 0, "changed": 0, "same": 0, "empty": 0}; live = set(); src = None; done = 0
    it = iter(items)
    while True:
        batch = []
        for x in it:
            batch.append(x)
            if len(batch) == batch_size:
                break
        if not batch:
            break
        prefetch(conn, batch)
        for source, uri, title, chunks, kw in batch:
            src = source; live.add(uri); n[upsert(conn, source, uri, title, chunks, **kw)] += 1
        done += len(batch); conn.commit()
        if done % 1280 < batch_size:
            print(f"  {name}: {done} documents ({time.time() - t0:.0f}s)", flush=True)
    removed = delete_missing(conn, src, live) if src else 0
    conn.commit(); print(f"{name}: {n}, removed {removed} ({time.time() - t0:.0f}s)", flush=True)


# ---------- sources ----------
def docs():
    files = [ROOT / "README.md"] + sorted((ROOT / "docs").rglob("*.md"))
    for f in files:
        rel = f.relative_to(ROOT).as_posix(); text = f.read_text(encoding="utf-8")
        title = next((ln.lstrip("# ").strip() for ln in text.splitlines() if ln.startswith("#")), rel)
        yield ("model_card" if "model_cards" in rel else "platform_doc", rel, title, C.markdown(text, title), {"meta": {"path": rel}})


def flatten(d, prefix="") -> list[str]:
    lines = []
    if isinstance(d, dict):
        for k, v in d.items():
            lines += flatten(v, f"{prefix}{k} / ")
    elif isinstance(d, list):
        if d and all(not isinstance(x, (dict, list)) for x in d):
            lines.append(f"{prefix.rstrip(' /')}: " + ", ".join(map(str, d[:40])))
        else:
            for i, v in enumerate(d[:40]):
                lines += flatten(v, f"{prefix}{i + 1} / ")
    else:
        lines.append(f"{prefix.rstrip(' /')}: {d}")
    return lines


def reports():
    for f in sorted(p_ for sub in ("ml", "nlp", "research") for p_ in (ROOT / "reports" / sub).rglob("*.json")):
        rel = f.relative_to(ROOT).as_posix()
        if f.stat().st_size > 3_000_000:
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        title = f"Report {rel}"; lines = flatten(d)[:600]
        yield "model_report", rel, title, C._pack(lines, title, prefix=f"[{rel}] "), {"meta": {"path": rel, "measured_file": rel}}


def skills():
    with connect() as c:
        tot = c.execute("SELECT ads_read FROM (SELECT sum(ads_read) AS ads_read FROM marts.mart_text_skill_base) x").fetchone()[0]
        rows = c.execute("""SELECT skill, max(category) cat, sum(ads) FILTER (WHERE level IS NOT NULL) ads, sum(ads) FILTER (WHERE level = 'required') req, sum(ads) FILTER (WHERE level = 'preferred') pref
                            FROM marts.mart_text_skill_cube GROUP BY skill HAVING sum(ads) >= 200 ORDER BY 3 DESC""").fetchall()
        for name, cat, ads, req, pref in rows:
            ctry = c.execute("SELECT country, sum(ads) a FROM marts.mart_text_skill_cube WHERE skill=%s GROUP BY 1 ORDER BY 2 DESC LIMIT 5", (name,)).fetchall()
            flds = c.execute("SELECT job_field, sum(ads) a FROM marts.mart_text_skill_cube WHERE skill=%s AND job_field <> 'Not classified' GROUP BY 1 ORDER BY 2 DESC LIMIT 4", (name,)).fetchall()
            pairs = c.execute("""SELECT CASE WHEN skill_a=%s THEN skill_b ELSE skill_a END o, sum(together) t FROM marts.mart_text_skill_pairs WHERE %s IN (skill_a, skill_b) GROUP BY 1 ORDER BY 2 DESC LIMIT 6""", (name, name)).fetchall()
            sk = next((s for s in SKILLS if s.name == name), None); alias = ", ".join(sorted(sk.aliases)[:8]) if sk else ""
            txt = (f"Skill: {name}. Category: {cat}. " + (f"Also written as: {alias}. " if alias else "") +
                   f"Named with confidence 0.6 or more in {int(ads):,} of the {int(tot):,} employer-written ads whose text was read ({100 * ads / tot:.1f}%). "
                   f"Required in {int(req or 0):,} ads and preferred in {int(pref or 0):,}. "
                   f"Countries with most ads naming it: " + ", ".join(f"{a} ({int(b):,})" for a, b in ctry) + ". "
                   "Job fields: " + ", ".join(f"{a} ({int(b):,})" for a, b in flds) + ". "
                   "Most often named together with: " + ", ".join(f"{a} ({int(b):,} ads)" for a, b in pairs) + f". Counted from the warehouse on {date.today()}; the ads are a collection, not the whole market.")
            yield "skill_profile", f"skill/{name}", f"Skill profile: {name}", [(f"skill {name}", txt)], {}


def employers():
    with connect() as c:
        rows = c.execute("""SELECT employer_key, employer, sum(ads) a FROM marts.mart_employer_cube GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 1500""").fetchall()
        for k, name, a in rows:
            ctry = c.execute("SELECT country, sum(ads) FROM marts.mart_employer_cube WHERE employer_key=%s GROUP BY 1 ORDER BY 2 DESC LIMIT 4", (k,)).fetchall()
            fld = c.execute("SELECT job_field, sum(ads) FROM marts.mart_employer_cube WHERE employer_key=%s GROUP BY 1 ORDER BY 2 DESC LIMIT 4", (k,)).fetchall()
            pay = c.execute("SELECT sum(ads_with_pay) FROM marts.mart_employer_cube WHERE employer_key=%s", (k,)).fetchone()[0]
            txt = (f"Employer: {name}. {int(a):,} real ads in our collection. Countries: " + ", ".join(f"{x} ({int(y):,})" for x, y in ctry) + ". Job fields: " + ", ".join(f"{x} ({int(y):,})" for x, y in fld) +
                   f". {int(pay or 0):,} of its ads state pay. Counted from the warehouse on {date.today()}; this describes ads we hold, not the company's real hiring.")
            yield "employer_profile", f"employer/{k}", f"Employer profile: {name}", [("profile", txt)], {"country": ctry[0][0] if ctry else None}


def markets():
    with connect() as c:
        rows = c.execute("SELECT country, real_ads, open_ads, not_known_closed_ads, closed_ads, employers, ads_with_pay, first_posted, last_posted FROM marts.mart_ads_by_country WHERE real_ads >= 100 ORDER BY 2 DESC").fetchall()
        for ctry, real, op, nkc, cl, emp, pay, fp, lp in rows:
            fld = c.execute("SELECT job_field, sum(ads) FROM marts.mart_ad_cube WHERE country=%s AND job_field <> 'Not classified' AND NOT is_ai_title GROUP BY 1 ORDER BY 2 DESC LIMIT 6", (ctry,)).fetchall()
            sk = c.execute("SELECT skill, sum(ads) FROM marts.mart_text_skill_cube WHERE country=%s AND NOT often_boilerplate GROUP BY 1 ORDER BY 2 DESC LIMIT 8", (ctry,)).fetchall()
            txt = (f"Job market summary for {ctry} (our collection, counted on {date.today()}). Real ads: {real:,}; open: {op:,}; not known to be closed: {nkc:,}; closed: {cl:,}; employers: {emp:,}. "
                   f"Ads stating pay: {pay:,} ({100 * pay / real:.1f}%). Posting dates run from {fp} to {lp}. Largest job fields by ads: " + ", ".join(f"{a} ({int(b):,})" for a, b in fld) +
                   ". Skills named in most ads: " + ", ".join(f"{a} ({int(b):,})" for a, b in sk) + ". These are ads we collected from the sources we are allowed to use; they do not cover the whole market.")
            yield "market_summary", f"market/{ctry}", f"Market summary: {ctry}", [("summary", txt)], {"country": ctry}


def ads(per_country: int = 2500, pakistan_all: bool = True):
    q = """SELECT f.ad_key, f.title, e.display_name, f.location_raw, k.name, f.posted_date, f.job_url, t.description
           FROM (SELECT f.*, row_number() OVER (PARTITION BY f.country_key ORDER BY f.posted_date DESC NULLS LAST, f.ad_key) rn FROM wh.fact_job_ads f
                 JOIN nlp.ad_text x USING (ad_key) LEFT JOIN nlp.dup d USING (ad_key)
                 WHERE f.record_type <> 'ai_profile' AND f.text_origin = 'employer' AND f.state <> 'closed' AND coalesce(d.is_kept, true) AND x.language = 'en' AND x.text_chars >= 400) f
           JOIN wh.dim_country k USING (country_key) JOIN wh.dim_employer e USING (employer_key) JOIN wh.job_ad_texts t USING (ad_key)
           WHERE f.rn <= CASE WHEN k.name = 'Pakistan' AND %s THEN 100000 ELSE %s END ORDER BY f.ad_key"""
    with connect() as c, c.cursor(name="ads") as cur:
        cur.execute(q, (pakistan_all, per_country))
        for ad_key, title, emp, loc, ctry, posted, url, desc in cur:
            ch = C.ad(title, emp, loc or ctry, desc)
            yield "job_ad", f"ad/{ad_key}", f"{title} at {emp}", ch, {"country": ctry, "ad_key": ad_key, "meta": {"employer": emp, "place": loc, "posted": str(posted), "url": url}}


SOURCES = {"docs": docs, "reports": reports, "skills": skills, "employers": employers, "markets": markets, "ads": ads}


def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name in (SOURCES if which == "all" else [which]):
        with connect() as conn:
            run(name, SOURCES[name](), conn)


if __name__ == "__main__":
    main()
