"""Title normalisation: many written forms of a title become one canonical role name.

"Sr. Software Engineer (m/f/d) - Berlin", "Senior Software Engineer II" and "Software Engineer, Senior"
all give the role "software engineer". The seniority that was taken out is kept as its own value.
"""
from __future__ import annotations

import re
import unicodedata

BRACKETS = re.compile(r"[\(\[\{][^\)\]\}]{0,80}[\)\]\}]")
GENDER = re.compile(r"(?i)\b(m\s*/\s*[fwdx]\s*/\s*[fwdxi]|[fwdhm]\s*/\s*[fwdhmx](\s*/\s*[fwdxi])?|all genders|gn|\(?w/m/d\)?)\b")
CODE = re.compile(r"(?i)(\b(req|requisition|job|ref|id|r)[\s#:.-]*[a-z]?-?\d[\w-]*|#\s*\d+|\b[a-z]{1,3}-\d{3,}\b|\b\d{5,}\b)")
TAIL_SPLIT = re.compile(r"\s+[-\u2013\u2014|:@]\s+|\s*,\s+(?=[A-Za-z])|\s*\|\s*")
WORKTYPE = re.compile(r"(?i)\b(full[- ]?time|part[- ]?time|permanent|temporary|temp|contract|contractor|casual|freelance|remote|hybrid|on[- ]?site|onsite|"
                      r"immediate(ly)? (start|available)|urgent(ly)?|hiring|now hiring|apply now|wanted|vacancy|opening|day shift|night shift|weekend[s]?)\b")
ABBREV = {"sr": "senior", "snr": "senior", "jr": "junior", "jnr": "junior", "mgr": "manager", "eng": "engineer", "engr": "engineer",
          "dev": "developer", "sw": "software", "hw": "hardware", "asst": "assistant", "assoc": "associate", "admin": "administrator",
          "exec": "executive", "dir": "director", "vp": "vice president", "svp": "vice president", "evp": "vice president",
          "rep": "representative", "tech": "technician", "swe": "software engineer", "sde": "software development engineer",
          "qa": "quality assurance", "hr": "human resources", "it": "it", "ui": "ui", "ux": "ux", "pm": "project manager",
          "sys": "systems", "ops": "operations", "mktg": "marketing", "acct": "accountant", "cust": "customer", "svc": "service",
          "mgmt": "management", "dept": "department", "ft": "", "pt": ""}
LEVEL_WORDS = {
    "intern": "Intern", "internship": "Intern", "trainee": "Intern", "apprentice": "Intern", "graduate": "Entry", "grad": "Entry",
    "junior": "Entry", "entry": "Entry", "senior": "Senior", "lead": "Lead", "principal": "Principal",
    "staff": "Principal", "head": "Head", "chief": "Chief", "distinguished": "Principal", "fellow": "Principal",
}
ROMAN = re.compile(r"(?i)\b(i{1,3}|iv|v|vi)\b$")
SHORT_COMMA = re.compile(r"([^,\-|:]{2,30}),\s+([^,\-|:]{2,20})")
GENERIC = {"specialist", "manager", "engineer", "associate", "analyst", "coordinator", "assistant", "officer", "consultant", "director",
           "executive", "representative", "technician", "administrator", "developer", "supervisor", "agent", "instructor", "teacher", "lecturer",
           "advisor", "adviser", "professor", "nurse", "clerk", "worker", "operator", "architect", "scientist", "partner", "vice president"}
STOP = {"and", "of", "the", "for", "a", "an", "in", "at", "to", "with", "-", "&", "/"}
WORDS = re.compile(r"[^\W_]+(?:[+#.][^\W_]+|\+\+|#)*", re.UNICODE)


def singular(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("sses"):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is", "ics")):
        return w[:-1]
    return w


def normalise(title: str | None) -> tuple[str, str]:
    """(canonical role, seniority marker or ''). Empty role when nothing useful is left."""
    if not title:
        return "", ""
    t = unicodedata.normalize("NFKC", title)
    t = BRACKETS.sub(" ", t)
    t = GENDER.sub(" ", t)
    t = CODE.sub(" ", t)
    m = SHORT_COMMA.fullmatch(t.strip())
    if m:  # "Engineer, Data" and "Software Engineer, Senior" are one title written in a different order
        t = f"{m.group(1)} {m.group(2)}"
    parts = [p for p in TAIL_SPLIT.split(t) if p and p.strip()]
    if len(parts) > 1:  # the role comes first; "- Berlin" and ", Remote" tails are places or work type
        head = WORKTYPE.sub(" ", parts[0])
        head_words = [ABBREV.get(w.lower(), w.lower()) for w in WORDS.findall(head)]
        bare = [w for w in head_words if w not in LEVEL_WORDS and w not in STOP]
        tail_words = WORDS.findall(parts[1])
        if bare and all(w in GENERIC for w in bare) and 1 <= len(tail_words) <= 4:
            t = f"{head} {parts[1]}"  # "Specialist - Payroll": the head alone says too little
        else:
            t = head if len(head_words) >= 2 or len(parts) == 2 and len(tail_words) <= 1 else " ".join(parts[:2])
    dropped = " ".join(parts[1:]) if len(parts) > 1 and t == parts[0] else ""
    t = WORKTYPE.sub(" ", t).lower()
    words = []
    for w in WORDS.findall(t):
        w = ABBREV.get(w, w)
        words.extend(w.split())
    level = ""
    for w in WORDS.findall(dropped.lower()):  # "Software Engineer, Senior" keeps its level
        w = ABBREV.get(w, w)
        if w in LEVEL_WORDS and len(dropped.split()) <= 2:
            level = LEVEL_WORDS[w]
    role = []
    for i, w in enumerate(words):
        if w in LEVEL_WORDS and len(words) > 1:
            level = level or LEVEL_WORDS[w]
            continue
        if re.fullmatch(r"(i{1,3}|iv|v|vi|[1-6])", w) and i == len(words) - 1 and len(words) > 1:
            level = level or ("Senior" if w in ("iii", "iv", "v", "vi", "3", "4", "5", "6") else "")
            continue
        if w in STOP:
            continue
        role.append(singular(w))
    return " ".join(role), level


MARKER_WORDS = re.compile(r"(?i)\b(full[- ]?time|part[- ]?time|permanent|temporary|temp|contract|contractor|casual|freelance|prn|relief|seasonal|remote|hybrid|pt|ft|night|nights|overnight|swing|evening|weekend)\b")
NUMERAL = re.compile(r"(?i)^(i{1,3}|iv|v|vi|[1-6])$")


def describe(title: str | None) -> tuple[str, frozenset[str], frozenset[str]]:
    """(role key, markers, rest). Two ads for the same vacancy must agree on role and markers (level, numeral, work type)
    and their "rest" (words left over such as a city or a market) must not contradict: neither may hold words the other lacks."""
    role, _ = normalise(title)
    role_words = set(role.split())
    t = unicodedata.normalize("NFKC", title or "")
    markers = {{"pt": "parttime", "ft": "fulltime", "nights": "night"}.get(k, k) for k in (re.sub(r"[^a-z]", "", m.group(0).lower()) for m in MARKER_WORDS.finditer(t))}
    outside = GENDER.sub(" ", CODE.sub(" ", BRACKETS.sub(" ", t))).lower()
    words = []
    for w in WORDS.findall(outside):
        words.extend(ABBREV.get(w, w).split())
    rest = set()
    # words inside brackets and code-like tokens (R-20020, 54, D68) also count: two ads that differ there are different vacancies
    for m in BRACKETS.finditer(t):
        for w in WORDS.findall(m.group(0).lower()):
            if w not in STOP and singular(w) not in role_words and not MARKER_WORDS.fullmatch(w):
                rest.add(singular(w))
    for m in CODE.finditer(t):
        rest.add("#" + re.sub(r"\W", "", m.group(0).lower()))
    for w in WORDS.findall(outside):
        if w in ("principal", "staff", "lead", "distinguished"):
            markers.add("w:" + w)
        if w.isdigit():
            rest.add("#" + w)
    for i, w in enumerate(words):
        if w in LEVEL_WORDS:
            markers.add(LEVEL_WORDS[w])
        elif NUMERAL.match(w) and (i == len(words) - 1 or w.isdigit() is False and len(words) > 1):
            markers.add("n" + w)
        elif w not in STOP and singular(w) not in role_words and not MARKER_WORDS.fullmatch(w) and not w.isdigit():
            rest.add(singular(w))
    return " ".join(sorted(role_words)), frozenset(markers), frozenset(rest)


def same_vacancy_possible(a: tuple[str, frozenset[str], frozenset[str]], b: tuple[str, frozenset[str], frozenset[str]], text_identical: bool = False) -> bool:
    """Same role and markers, and the leftover words agree. One side having extra words (a team, a language, a sub-title) means a different variant,
    unless the texts are word for word the same (text_identical), where a shorter title is the same ad listed under a fuller name."""
    if a[0] != b[0] or a[1] != b[1]:
        return False
    return a[2] == b[2] or (text_identical and (a[2] <= b[2] or b[2] <= a[2]))
