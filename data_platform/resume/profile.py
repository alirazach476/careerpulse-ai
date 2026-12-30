"""Extracts a profile from resume text with rules and the platform's skill reader. Every string in the profile is copied from the resume: nothing is invented, and
fields it cannot find are null or empty. The user can edit the profile; analysis always uses the edited profile. Email and phone are not stored, only whether they exist."""
from __future__ import annotations

import re
from datetime import date

SECTIONS = {
    "summary": r"summary|profile|objective|about me", "experience": r"(work |professional |employment )?(experience|history)|employment", "education": r"education|academic|qualifications?",
    "skills": r"(technical |key |core )?skills|technologies|competenc\w+", "projects": r"projects?|portfolio", "certifications": r"certifications?|certificates?|licen[cs]es?|courses",
    "languages": r"languages?", "achievements": r"achievements?|awards?|honou?rs|accomplishments",
}
HEAD = re.compile(r"^\s*(?:#+\s*)?([A-Za-z &/]{3,40}?)\s*:?\s*$")
DEGREE = re.compile(r"\b(ph\.?d|doctorate|master'?s?|m\.?sc|m\.?s\.?|mba|m\.?eng|bachelor'?s?|b\.?sc|b\.?s\.?|b\.?eng|b\.?tech|b\.?a\.?|diploma|associate degree|high school)\b", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{8,16}\d)(?!\d)")
URL = re.compile(r"(?:https?://)?(?:www\.)?(?:github\.com|linkedin\.com/in|gitlab\.com|kaggle\.com)/[\w./%-]+|https?://[\w.-]+\.[a-z]{2,}(?:/[\w./%?=&-]*)?", re.I)
RANGE = re.compile(r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+)?((?:19|20)\d{2})\s*(?:-|–|—|to)\s*(?:((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+)?((?:19|20)\d{2})|(present|current|now|ongoing))", re.I)
YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b", re.I)
VERBS = set("built developed designed led managed created improved reduced increased delivered implemented launched analysed analyzed automated optimised optimized migrated trained mentored wrote deployed supported coordinated negotiated sold achieved established maintained organised organized researched resolved produced taught cared administered".split())
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def split_sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"_top": []}; cur = "_top"
    for line in text.splitlines():
        s = line.strip()
        if not s: continue
        m = HEAD.match(s)
        key = next((k for k, pat in SECTIONS.items() if m and re.fullmatch(pat, m.group(1).strip(), re.I)), None) if m else None
        if key: cur = key; out.setdefault(cur, []); continue
        out.setdefault(cur, []).append(s)
    return out


def _months(a: str | None, y1: str, b: str | None, y2: str | None, now: bool) -> int:
    today = date.today(); s = int(y1) * 12 + (MONTHS.get((a or "jan").strip()[:3].lower(), 1) - 1)
    e = today.year * 12 + today.month - 1 if now or not y2 else int(y2) * 12 + (MONTHS.get((b or "dec").strip()[:3].lower(), 12) - 1)
    return max(0, e - s + 1)


def estimate_years(text: str) -> float | None:
    """Years covered by the date ranges in the text (overlaps counted once). An estimate; None when no range is written."""
    spans = []
    for m in RANGE.finditer(text):
        a, y1, b, y2, now = m.groups(); s = int(y1) * 12 + (MONTHS.get((a or "jan").strip()[:3].lower(), 1) - 1); n = _months(a, y1, b, y2, bool(now))
        if 0 < n < 12 * 50: spans.append((s, s + n))
    if not spans: return None
    spans.sort(); tot = 0; cs, ce = spans[0]
    for s, e in spans[1:]:
        if s <= ce: ce = max(ce, e)
        else: tot += ce - cs; cs, ce = s, e
    return round((tot + ce - cs) / 12, 1)


def extract(text: str) -> dict:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    from data_platform.agents import tools as A  # the same skill reader as for ads
    sec = split_sections(text); lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    first = lines[0] if lines else ""
    name = first if 2 <= len(first.split()) <= 4 and re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", first) and not any(re.fullmatch(p, first, re.I) for p in SECTIONS.values()) else None
    skills = {}
    out = A.call("analyze_resume", {"text": text if len(text) >= 80 else text + " " * 80})
    if out.ok:
        skills = {k: {"surface": v["surface"], "source": "read from text"} for k, v in out.data["skills"].items()}
    edu = [ln[:160] for ln in sec.get("education", [])[:6]] or [ln[:160] for ln in lines if DEGREE.search(ln)][:4]
    years_text = sorted({int(y) for y in YEARS.findall(text) if 0 < int(y) < 50})
    links = sorted({u.rstrip(".,;)") for u in URL.findall(text)})[:6]
    langs = [x.strip() for ln in sec.get("languages", [])[:3] for x in re.split(r"[,;|•]", ln) if 1 < len(x.strip()) < 40][:10]
    certs = [ln[:140] for ln in sec.get("certifications", [])[:8]] or [ln[:140] for ln in lines if re.search(r"\bcertified|certification\b", ln, re.I)][:6]
    exp_lines = [ln[:160] for ln in sec.get("experience", []) if RANGE.search(ln)][:12]
    bullets = [ln for ln in lines if re.match(r"^[-•*▪●]\s*\S", ln) or (ln.split() and ln.split()[0].lower().strip(",.:;") in VERBS)]
    quant = [b for b in bullets if re.search(r"\d", b)]
    return {
        "name_guess": name, "has_email": bool(EMAIL.search(text)), "has_phone": bool(PHONE.search(text)), "links": links,
        "sections_found": [k for k in SECTIONS if sec.get(k)], "education": edu, "degrees_mentioned": sorted({m.group(0).title() for m in DEGREE.finditer(" ".join(edu))})[:5],
        "experience_entries": exp_lines, "estimated_years_from_dates": estimate_years(text), "years_stated_in_text": years_text,
        "skills": skills, "projects": [ln[:160] for ln in sec.get("projects", [])[:8]], "certifications": certs, "languages": langs,
        "achievement_lines": len(bullets), "achievement_lines_with_numbers": len(quant), "words": len(text.split()),
        "notes": ["Everything above was copied from your resume by rules; check it and correct it.", "Skills are read with a rule-based reader (about 6 in 10 found in ads are right). Add or remove skills below."],
    }


def clean_profile(p: dict) -> dict:
    """User edits come back through here: only known keys, bounded sizes, plain strings."""
    def strs(x, n, m=160): return [str(i).strip()[:m] for i in (x or [])[:n] if str(i).strip()]
    sk = p.get("skills") or {}
    skills = {str(k).strip()[:60]: {"surface": str((v or {}).get("surface", k))[:60], "source": str((v or {}).get("source", "added by you"))[:30]} for k, v in list(sk.items())[:100] if str(k).strip()}
    yrs = p.get("estimated_years_from_dates")
    return {"name_guess": (str(p["name_guess"]).strip()[:80] if p.get("name_guess") else None), "has_email": bool(p.get("has_email")), "has_phone": bool(p.get("has_phone")), "links": strs(p.get("links"), 6, 200),
            "sections_found": [s for s in (p.get("sections_found") or []) if s in SECTIONS], "education": strs(p.get("education"), 8), "degrees_mentioned": strs(p.get("degrees_mentioned"), 6, 40),
            "experience_entries": strs(p.get("experience_entries"), 15), "estimated_years_from_dates": float(yrs) if isinstance(yrs, (int, float)) and 0 <= yrs < 60 else None,
            "years_stated_in_text": [int(y) for y in (p.get("years_stated_in_text") or []) if isinstance(y, int) and 0 < y < 60][:5], "skills": skills, "projects": strs(p.get("projects"), 10),
            "certifications": strs(p.get("certifications"), 10), "languages": strs(p.get("languages"), 10, 40), "achievement_lines": int(p.get("achievement_lines") or 0),
            "achievement_lines_with_numbers": int(p.get("achievement_lines_with_numbers") or 0), "words": int(p.get("words") or 0), "notes": strs(p.get("notes"), 4, 200)}
