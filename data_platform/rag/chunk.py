"""Section-aware chunking. Chunks are 40 to 160 words, break at headings or sentence ends and keep the section name, so an answer can say where its evidence came from."""
from __future__ import annotations

import hashlib
import re

from data_platform.nlp import text as T

MAX_WORDS, MIN_WORDS = 160, 25


def words(t: str) -> int:
    return len(t.split())


def digest(t: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", " ", t).strip().lower().encode()).hexdigest()[:32]


def _pack(parts: list[str], section: str, prefix: str = "") -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []; cur: list[str] = []; n = 0
    split: list[str] = []
    for p in parts:   # a single line longer than the limit is cut at sentence ends (or at the limit when it has none)
        if words(p) <= MAX_WORDS:
            split.append(p); continue
        for sent in re.split(r"(?<=[.!?])\s+", p):
            ws = sent.split()
            split.extend(" ".join(ws[i:i + MAX_WORDS]) for i in range(0, len(ws), MAX_WORDS))
    for p in split:
        w = words(p)
        if cur and n + w > MAX_WORDS:
            out.append((section, (prefix + " ".join(cur)).strip())); cur, n = [], 0
        cur.append(p); n += w
    if cur:
        out.append((section, (prefix + " ".join(cur)).strip()))
    return out


def markdown(text: str, title: str) -> list[tuple[str, str]]:
    """Split on headings; tables and lists stay with their heading. Returns (section path, chunk text)."""
    chunks: list[tuple[str, str]] = []; path: list[str] = []; buf: list[str] = []

    def flush() -> None:
        body = [b for b in buf if b.strip()]
        if body:
            sec = " > ".join([title] + path) if path else title
            # keep each line (table row, bullet, paragraph) whole; pack lines up to the size limit, repeating the section name at the start
            chunks.extend(_pack(["\n".join(body)] if words(" ".join(body)) <= MAX_WORDS else body, sec, prefix=f"[{sec}] "))
        buf.clear()
    for line in text.splitlines():
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            flush(); level = len(m.group(1)); path[:] = path[: level - 1] + [m.group(2).strip()]
        else:
            buf.append(line)
    flush()
    return [(s, t) for s, t in chunks if words(t) >= 8]


def ad(title: str, employer: str, place: str, description: str, max_chunks: int = 4) -> list[tuple[str, str]]:
    """Chunks of one job ad. Standard paragraphs (equal-opportunity, how to apply) are left out. The first chunk starts with title, employer and place."""
    head = f"{title}. {employer}. {place}. ".replace(" . ", " ")
    sents = [s for s in T.split(T.clean(description)) if not s.standard and s.section not in ("benefits", "legal")]
    by: list[tuple[str, list[str]]] = []
    for s in sents:
        if by and by[-1][0] == s.section:
            by[-1][1].append(s.text)
        else:
            by.append((s.section, [s.text]))
    out: list[tuple[str, str]] = []
    for sec, parts in by:
        out.extend(_pack(parts, sec))
    merged: list[tuple[str, str]] = []
    for sec, t in out:  # glue tiny pieces to the previous chunk
        if merged and words(t) < MIN_WORDS and words(merged[-1][1]) + words(t) <= MAX_WORDS + 40:
            merged[-1] = (merged[-1][0], merged[-1][1] + " " + t)
        else:
            merged.append((sec, t))
    merged = merged[:max_chunks]
    if merged:
        merged[0] = (merged[0][0], head + merged[0][1])
    return merged
