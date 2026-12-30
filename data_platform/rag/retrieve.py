"""Retrieval: dense vectors, PostgreSQL full-text search, fusion, reranking, query rewriting, context compression.

Five ways to search are kept side by side so they can be compared (see evaluate.py):
  dense          vector search only (cosine on the MiniLM vectors, pgvector HNSW)
  lexical        PostgreSQL full-text ranking (ts_rank_cd over an OR query; this is not exactly BM25)
  hybrid         dense and lexical lists joined by Reciprocal Rank Fusion
  hybrid+rerank  hybrid top 30 re-scored by a cross-encoder (ms-marco MiniLM, English)
  agentic        rule-based query rewriting and filters, three query variants, fusion, then reranking
Retrieved text is data. It is returned inside a Hit and never run or obeyed; see copilot.py for the injection screen.
"""
from __future__ import annotations

import functools
import re
import threading
from dataclasses import dataclass, field

import numpy as np

from data_platform.rag.ingest import embed, vec
from data_platform.warehouse.load import connect

STOP = set("a an the of in on at to for and or is are was were be been what which who how many much do does did can i me my we our you your with from by as it its this that these those there their about into than then show tell give list find any".split())
SYN = {"pay": "salary compensation wage", "salary": "pay compensation wage", "jobs": "job openings vacancies roles", "job": "role vacancy", "ml": "machine learning", "ai": "artificial intelligence",
       "wfh": "remote", "remote": "work from home remote", "demand": "most named ads skills", "uk": "United Kingdom", "usa": "United States", "us": "United States", "uae": "United Arab Emirates"}


@dataclass
class Hit:
    chunk_id: int; doc_id: int; source: str; uri: str; title: str; section: str; text: str; score: float = 0.0; country: str | None = None
    meta: dict = field(default_factory=dict); ranks: dict = field(default_factory=dict)


@functools.lru_cache(maxsize=1)
def countries() -> list[str]:
    with connect() as c:
        return sorted((r[0] for r in c.execute("SELECT name FROM wh.dim_country").fetchall()), key=len, reverse=True)


def detect_country(q: str) -> str | None:
    for c in countries():
        if re.search(rf"(?<!\w){re.escape(c.lower())}(?!\w)", q.lower()):
            return c
    for abbr, full in (("uk", "United Kingdom"), ("usa", "United States"), ("us", "United States"), ("uae", "United Arab Emirates")):
        if re.search(rf"\b{abbr}\b", q.lower()):
            return full
    return None


def terms(q: str) -> list[str]:
    return [w for w in re.findall(r"[A-Za-z0-9+#.]+", q.lower()) if w not in STOP and len(w) > 1]


def rewrite(q: str) -> dict:
    """Rule-based rewrite: filters (country, source hint) and two extra query variants. No language model is used."""
    t = terms(q); exp = []
    for w in t:
        exp.append(w); exp += SYN.get(w, "").split()
    ctry = detect_country(q); ql = q.lower()
    src = None
    if re.search(r"market|summary|overview|how many ads|how many jobs", ql): src = ["market_summary", "employer_profile", "skill_profile"]
    elif re.search(r"model card|model|accuracy|f1|mae|forecast|classifier", ql): src = ["model_card", "model_report", "platform_doc"]
    elif re.search(r"\bskill\b|skills", ql) and not re.search(r"\bjobs?\b|hiring|openings", ql): src = ["skill_profile", "market_summary"]
    elif re.search(r"jobs?|hiring|vacanc|openings|apply|position|roles?\b", ql): src = ["job_ad"]
    return {"original": q, "keywords": " ".join(t), "expanded": " ".join(dict.fromkeys(exp)), "country": ctry, "sources": src}


def _where(sources, country, deleted_alias="d") -> tuple[str, list]:
    cl, args = [], []
    if sources:
        cl.append(f"{deleted_alias}.source = ANY(%s)"); args.append(list(sources))
    if country:
        cl.append(f"({deleted_alias}.country = %s OR {deleted_alias}.country IS NULL)"); args.append(country)
    return (" AND " + " AND ".join(cl)) if cl else "", args


COLS = "c.chunk_id, c.doc_id, d.source, d.uri, d.title, c.section, c.text, d.country, d.metadata"


def _hits(rows) -> list[Hit]:
    return [Hit(r[0], r[1], r[2], r[3], r[4], r[5], r[6], country=r[7], meta=r[8] or {}) for r in rows]


def dense(query: str, k: int = 30, sources=None, country=None) -> list[Hit]:
    v = vec(embed([query])[0]); w, a = _where(sources, country)
    with connect() as c:
        c.execute("SET hnsw.ef_search = 200"); c.execute("SET hnsw.iterative_scan = relaxed_order")
        rows = c.execute(f"SELECT {COLS} FROM rag.chunk c JOIN rag.document d USING (doc_id) WHERE true {w} ORDER BY c.embedding <=> %s::halfvec LIMIT %s", (*a, v, k)).fetchall()
    return _hits(rows)


_LEXICAL_SLOTS = threading.BoundedSemaphore(3)   # parallel database workers share one memory area (256 MB in the container): 16 searches at once ran it out and returned errors (measured); the rest wait their turn


def lexical(query: str, k: int = 30, sources=None, country=None) -> list[Hit]:
    t = [re.sub(r"[^a-z0-9]", "", x) for x in terms(query)]; t = [x for x in dict.fromkeys(t) if x]
    if not t:
        return []
    tsq = " | ".join(t); w, a = _where(sources, country)
    with _LEXICAL_SLOTS, connect() as c:
        rows = c.execute(f"SELECT {COLS} FROM rag.chunk c JOIN rag.document d USING (doc_id), to_tsquery('english', %s) q WHERE c.tsv @@ q {w} ORDER BY ts_rank_cd(c.tsv, q, 32) DESC LIMIT %s", (tsq, *a, k)).fetchall()
    return _hits(rows)


def rrf(lists: list[list[Hit]], names: list[str], k: int = 60, top: int = 30) -> list[Hit]:
    """Reciprocal Rank Fusion: score = sum over lists of 1 / (60 + rank)."""
    by: dict[int, Hit] = {}
    for hl, nm in zip(lists, names):
        for r, h in enumerate(hl, 1):
            x = by.setdefault(h.chunk_id, h); x.score += 1.0 / (k + r); x.ranks[nm] = r
    for h in by.values():
        pass
    return sorted(by.values(), key=lambda h: -h.score)[:top]


def hybrid(query: str, k: int = 30, sources=None, country=None) -> list[Hit]:
    for_ = [dense(query, k, sources, country), lexical(query, k, sources, country)]
    for lst in for_:
        for h in lst:
            h.score = 0.0
    return rrf(for_, ["dense", "lexical"], top=k)


@functools.lru_cache(maxsize=1)
def _cross():
    from sentence_transformers import CrossEncoder
    return CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", device="cpu", max_length=256)


def rerank(query: str, hits: list[Hit], top: int = 10) -> list[Hit]:
    if not hits:
        return []
    s = _cross().predict([(query, h.text[:1500]) for h in hits], batch_size=32, show_progress_bar=False)
    for h, x in zip(hits, s):
        h.ranks["fusion_rank"] = h.ranks.get("fusion_rank", 0); h.score = float(x)
    return sorted(hits, key=lambda h: -h.score)[:top]


def agentic(query: str, top: int = 10, sources=None) -> tuple[list[Hit], dict]:
    rw = rewrite(query); lists, names = [], []
    if sources:   # the caller's source list wins over the rule-based hint
        rw["sources"] = list(sources)
    for nm, q in (("original", query), ("keywords", rw["keywords"] or query), ("expanded", rw["expanded"] or query)):
        for h_name, fn in (("dense", dense), ("lexical", lexical)):
            lst = fn(q, 20, rw["sources"], rw["country"])
            for h in lst: h.score = 0.0
            lists.append(lst); names.append(f"{nm}/{h_name}")
    fused = rrf(lists, names, top=30)
    return rerank(query, fused, top), rw


def search(query: str, mode: str = "hybrid+rerank", top: int = 10, sources=None, country=None) -> list[Hit]:
    if mode == "dense": return dense(query, top, sources, country)
    if mode == "lexical": return lexical(query, top, sources, country)
    if mode == "hybrid": return hybrid(query, top, sources, country)
    if mode == "hybrid+rerank": return rerank(query, hybrid(query, 30, sources, country), top)
    if mode == "agentic": return agentic(query, top, sources)[0]
    raise ValueError(mode)


def compress(query: str, text: str, max_sentences: int = 3) -> str:
    """Keeps the sentences that share most words with the question, in their original order."""
    sents = [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 20]
    if len(sents) <= max_sentences:
        return text.strip()
    q = set(terms(query)); sc = [(len(q & set(terms(s))) / (1 + 0.02 * len(s.split())), i) for i, s in enumerate(sents)]
    keep = sorted(i for _, i in sorted(sc, reverse=True)[:max_sentences])
    return " ".join(sents[i].strip() for i in keep)


_ = np
