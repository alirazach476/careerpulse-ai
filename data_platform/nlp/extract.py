"""Skill extraction from job text with two ways of finding matches.

A. dictionary and regular expressions on the cleaned text (fast; used for the whole list)
B. spaCy rule-based matching on word forms (slower; tried on a sample)

Both feed the same step that decides required, preferred or only mentioned, drops standard company
paragraphs, and keeps the exact place in the text (evidence) and a rough confidence.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from data_platform.nlp import text as T
from data_platform.nlp.taxonomy import SKILLS, Skill

LEVELS = {"required": 3, "preferred": 2, "mentioned": 1}
PREFERRED_CUE = re.compile(
    r"(?i)\b(nice[- ]to[- ]have|preferred|prefer(?:ably)?|a plus|is a plus|bonus|desirable|desired|ideally|advantage|"
    r"beneficial|an asset|would be (?:a |an )?(?:plus|great|nice|helpful|beneficial|advantageous)|good to have|familiarity|exposure to|nice if)\b"
)
REQUIRED_CUE = re.compile(
    r"(?i)\b(required|requirements?|must|minimum|essential|mandatory|proficien\w*|strong|solid|expert\w*|extensive|proven|"
    r"demonstrated|hands[- ]on|experience (?:with|in|of|using)|\d+\+? years|ability to|knowledge of|degree in|"
    r"you (?:have|are|bring)|fluen\w*|excellent|working knowledge|deep understanding)\b"
)
TECH = {"Programming language", "Framework or library", "Database", "Cloud platform", "Data engineering", "Machine learning"}
SEP = re.compile(r"[\s\-]+")


@dataclass
class Found:
    skill_id: int
    level: str
    confidence: float
    start: int
    end: int
    surface: str
    section: str
    mentions: int = 1


@dataclass
class Result:
    found: list[Found] = field(default_factory=list)
    dropped_standard: int = 0  # matches inside standard company paragraphs


def norm(s: str) -> str:
    return SEP.sub(" ", s.strip().lower())


TOKEN = re.compile(r"\.?[^\W_][\w]*(?:[./+#][^\W_][\w]*)*(?:\+\+|\+|#)?")
MAX_WORDS = 5
GAP = re.compile(r"[ \t\u00a0\-]+")  # words of one skill sit on one line, joined by spaces or a hyphen


def tokens(s: str) -> list[tuple[str, int, int]]:
    """Words with their place; C++, C#, .NET, Node.js and CI/CD stay whole."""
    return [(m.group(0), m.start(), m.end()) for m in TOKEN.finditer(s)]


def aliases(sk: Skill) -> list[tuple[str, bool]]:
    """(alias, case_sensitive) pairs. In a case-sensitive skill the name and short aliases are exact-case."""
    out = [(sk.name, sk.case_sensitive)] if sk.name_matches else []
    for a in sk.aliases:
        out.append((a, sk.case_sensitive and (len(a) <= 3 or norm(a) == norm(sk.name))))
    return out


class Dictionary:
    """Looks up runs of up to five words in the taxonomy; longest run wins."""

    def __init__(self, skills: list[Skill] = SKILLS):
        self.ci: dict[tuple[str, ...], Skill] = {}
        self.cs: dict[tuple[str, ...], Skill] = {}
        for sk in skills:
            for a, exact in aliases(sk):
                words = tuple(w for w, _, _ in tokens(a))
                if not words:
                    continue
                if exact:
                    self.cs.setdefault(words, sk)
                else:
                    self.ci.setdefault(tuple(w.lower() for w in words), sk)
        # longest alias starting with each word: most words in an ad start no alias at all and are skipped
        self.longest: dict[str, int] = {}
        for k in self.ci:
            self.longest[k[0]] = max(self.longest.get(k[0], 0), len(k))
        for k in self.cs:
            self.longest[k[0].lower()] = max(self.longest.get(k[0].lower(), 0), len(k))

    def matches(self, text: str) -> list[tuple[Skill, int, int]]:
        toks = tokens(text)
        low = [t[0].lower() for t in toks]
        out: list[tuple[Skill, int, int]] = []
        i = 0
        while i < len(toks):
            hit = None
            w0 = low[i]
            longest = max(self.longest.get(w0, 0), self.longest.get(w0[:-1], 0) if len(w0) >= 5 else 0, self.longest.get(w0[:-2], 0) if len(w0) >= 6 else 0)
            if longest == 0 and "/" not in w0:
                i += 1
                continue
            for n in range(min(longest or 1, len(toks) - i), 0, -1):
                key_ci = tuple(low[i : i + n])
                sk = self.ci.get(key_ci)
                if sk is None and n == 1:
                    w = key_ci[0]
                    if len(w) >= 5 and w.endswith("s") and (w[:-1],) in self.ci:
                        sk = self.ci[(w[:-1],)]
                    elif len(w) >= 6 and w.endswith("es") and (w[:-2],) in self.ci:
                        sk = self.ci[(w[:-2],)]
                if sk is None:
                    sk = self.cs.get(tuple(t[0] for t in toks[i : i + n])) if sk is None else sk
                if sk is not None and n > 1 and not all(GAP.fullmatch(text[toks[j][2] : toks[j + 1][1]]) for j in range(i, i + n - 1)):
                    sk = None
                if sk is not None:
                    hit = (sk, toks[i][1], toks[i + n - 1][2], n)
                    break
            if hit:
                out.append(hit[:3])
                i += hit[3]
            else:
                if "/" in toks[i][0]:  # "EMA/EMR": look at each part on its own
                    pos = toks[i][1]
                    for part in toks[i][0].split("/"):
                        sk = self.ci.get((part.lower(),))
                        if sk is not None:
                            out.append((sk, pos, pos + len(part)))
                        pos += len(part) + 1
                i += 1
        return out


DICTIONARY: Dictionary | None = None


def dictionary() -> Dictionary:
    global DICTIONARY
    if DICTIONARY is None:
        DICTIONARY = Dictionary()
    return DICTIONARY


def match_dictionary(text: str) -> list[tuple[Skill, int, int]]:
    return _longest(dictionary().matches(text))


def sentence_level(sent: T.Sentence) -> str:
    s = sent.text
    if PREFERRED_CUE.search(s) or sent.section == "preferred":
        return "preferred"
    if sent.section == "required" or REQUIRED_CUE.search(s):
        return "required"
    return "mentioned"


def finalize(text: str, raw: list[tuple[Skill, int, int]], sents: list[T.Sentence] | None = None) -> Result:
    """Turns raw matches into skills with level, evidence and confidence."""
    res = Result()
    if not raw:
        return res
    sents = sents if sents is not None else T.split(text)
    starts = [s.start for s in sents]
    import bisect

    def sent_of(pos: int) -> T.Sentence | None:
        i = bisect.bisect_right(starts, pos) - 1
        return sents[i] if i >= 0 and sents[i].start <= pos < sents[i].end + 1 else None

    plain = [(sk, a, b) for sk, a, b in raw if not sk.needs_context and sk.category in TECH]
    plain_pos = [a for _, a, _ in plain]
    keep: dict[int, Found] = {}
    for sk, a, b in sorted(raw, key=lambda r: r[1]):
        sent = sent_of(a)
        if sent is None:
            continue
        if sk.needs_context:
            # Go, R and C count only with another skill in the same sentence
            if not any(sent.start <= p < sent.end and p != a for p in plain_pos):
                continue
            if len(sk.name) <= 2 and (text[max(a - 1, 0) : a] in "-/" or text[b : b + 1] in "-/"):
                continue  # "C-level", "R/W" are not languages
        if sent.standard:
            res.dropped_standard += 1
            continue
        level = sentence_level(sent)
        known = sent.section not in ("none", "about")
        conf = 0.55 + (0.15 if not (sk.case_sensitive or sk.needs_context) else 0.05) + (0.1 if known else 0)
        conf += 0.05 if text[a:b].lower() == sk.name.lower() else 0
        conf -= 0.2 if (sk.needs_context or sk.boilerplate) else 0
        conf -= 0.3 if sent.section == "about" else 0  # company introduction, not what the job asks for
        cur = keep.get(sk.skill_id)
        if cur is None:
            keep[sk.skill_id] = Found(sk.skill_id, level, conf, a, b, text[a:b], sent.section)
        else:
            cur.mentions += 1
            if LEVELS[level] > LEVELS[cur.level]:
                cur.level, cur.start, cur.end, cur.surface, cur.section = level, a, b, text[a:b], sent.section
            cur.confidence = max(cur.confidence, conf)
    for f in keep.values():
        if f.mentions > 1:
            f.confidence += 0.1
        f.confidence = round(min(max(f.confidence, 0.3), 0.95), 2)
    res.found = sorted(keep.values(), key=lambda f: f.start)
    return res


def extract(raw_text: str | None, method=match_dictionary) -> Result:
    t = T.clean(raw_text)
    return finalize(t, method(t)) if t else Result()


# --- B. spaCy rule-based -------------------------------------------------------
class SpacyMatcher:
    """Matches on lower-cased word forms after spaCy splits the text into tokens (lemmas, so 'databases' = 'database')."""

    def __init__(self, skills: list[Skill] = SKILLS):
        import spacy
        from spacy.matcher import PhraseMatcher

        self.nlp = spacy.load("en_core_web_sm", disable=["parser", "ner"])
        self.matcher = PhraseMatcher(self.nlp.vocab, attr="LEMMA")
        self.by_key: dict[str, Skill] = {}
        for sk in skills:
            for a, _ in aliases(sk):
                key = f"{sk.skill_id}:{norm(a)}"
                self.by_key[key] = sk
                self.matcher.add(key, [self.nlp(a.lower())])

    def __call__(self, text: str) -> list[tuple[Skill, int, int]]:
        doc = self.nlp(text[:20000])
        out = []
        for key, i, j in self.matcher(doc):
            span = doc[i:j]
            sk = self.by_key[self.nlp.vocab.strings[key]]
            a, b = span.start_char, span.end_char
            surface = text[a:b]
            if sk.case_sensitive and (len(sk.name) <= 3 or surface.lower() == sk.name.lower()) and surface != sk.name:
                continue  # exact-case words must keep their case
            out.append((sk, a, b))
        return _longest(out)


def _longest(found: list[tuple[Skill, int, int]]) -> list[tuple[Skill, int, int]]:
    """Of overlapping matches keep the longest (so 'Spring Boot' beats 'Spring')."""
    out: list[tuple[Skill, int, int]] = []
    for m in sorted(found, key=lambda r: (r[1], -(r[2] - r[1]))):
        if out and m[1] < out[-1][2]:
            continue
        out.append(m)
    return out
