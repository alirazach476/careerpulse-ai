"""Text preparation for job ads: cleaning, language, sentences, sections and standard paragraphs.

Technical tokens such as C++, C#, .NET, Node.js and CI/CD are kept as they are.
"""
from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass

TAG = re.compile(r"<[^>]{1,200}>")
BREAKS = re.compile(r"(?i)<\s*(br|/p|/li|/div|/h[1-6]|/tr)\s*/?>|<\s*li[^>]*>")
SPACES = re.compile(r"[ \t\u00a0\u2000-\u200b\u202f\u3000]+")
BULLET = re.compile(r"^\s*(?:[-*\u2022\u25cf\u25aa\u25e6\u2023\u2043\u00b7>]+|\d{1,2}[.)])\s+")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u200b-\u200f\u2028\u2029\ufeff]")
SENT = re.compile(r"(?<=[.!?;])\s+(?=[A-Z0-9\"'(])")


def clean(raw: str | None) -> str:
    """Plain text with one paragraph or bullet per line."""
    if not raw:
        return ""
    t = BREAKS.sub("\n", raw)
    t = TAG.sub(" ", t) if "<" in t else t
    t = html.unescape(t) if "&" in t else t
    t = unicodedata.normalize("NFKC", t)
    t = CONTROL.sub("", t).replace("\r\n", "\n").replace("\r", "\n")
    lines = [SPACES.sub(" ", ln).strip() for ln in t.split("\n")]
    out: list[str] = []
    for ln in lines:
        if ln or (out and out[-1]):
            out.append(ln)
    return "\n".join(out).strip()


def sentences(text: str) -> list[tuple[int, int]]:
    """(start, end) of each sentence or bullet; a line break always ends one."""
    spans: list[tuple[int, int]] = []
    pos = 0
    for line in text.split("\n"):
        start = pos
        if line.strip():
            last = 0
            for m in SENT.finditer(line):
                spans.append((start + last, start + m.start()))
                last = m.end()
            spans.append((start + last, start + len(line)))
        pos += len(line) + 1
    return [(a, b) for a, b in spans if b > a]


# --- language -----------------------------------------------------------------
STOP = {
    "en": "the and of to in for with a is on you will our be as are we your or an at by that this from have experience work team".split(),
    "fr": "le la les des de du et en pour avec une un est sur vous nous votre dans que qui au aux par poste experience equipe".split(),
    "de": "der die das und von mit für zu den im ist wir sie ihre eine ein auf bei als oder erfahrung aufgaben".split(),
    "es": "el la los las de del y en para con una un es su por que se al nuestro puesto experiencia equipo trabajo".split(),
    "it": "il lo la gli le di del e in per con una un è che si nel nella dei delle sono esperienza lavoro posizione".split(),
    "pt": "o a os as de do da e em para com uma um é que se no na dos das são experiência vaga trabalho equipe".split(),
    "nl": "de het een en van voor met is op te in je wij ons ervaring werk team".split(),
}
WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
SCRIPTS = [
    ("ru", re.compile("[\u0400-\u04ff]")), ("zh", re.compile("[\u4e00-\u9fff]")),
    ("ja", re.compile("[\u3040-\u30ff]")), ("ko", re.compile("[\uac00-\ud7af]")),
    ("ar", re.compile("[\u0600-\u06ff]")), ("th", re.compile("[\u0e00-\u0e7f]")),
    ("hi", re.compile("[\u0900-\u097f]")),
]


def language(text: str) -> str:
    """Two-letter code from script and common-word counts; 'und' when it cannot tell."""
    sample = text[:1500]
    letters = sum(c.isalpha() for c in sample)
    if letters < 40:
        return "und"
    for code, rx in SCRIPTS:
        if len(rx.findall(sample)) > 0.3 * letters:
            return "ja" if code == "zh" and re.search("[\u3040-\u30ff]", sample) else code
    words = [w.lower() for w in WORD.findall(sample)]
    if len(words) < 15:
        return "und"
    scores = {k: sum(w in v for w in words) / len(words) for k, v in ((k, set(v)) for k, v in STOP.items())}
    best, score = max(scores.items(), key=lambda kv: kv[1])
    runner = sorted(scores.values())[-2]
    return best if score >= 0.12 and score > 1.15 * runner else "und"


# --- sections ------------------------------------------------------------------
SECTION_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("legal", re.compile(r"(?i)^(equal (employment )?opportunity|eeo|diversity|disclaimer|privacy|how to apply|application (process|instructions)|apply (now|today|here)|notice|accommodation)")),
    ("benefits", re.compile(r"(?i)^(benefits?|perks|what we offer|we offer|our offer|compensation|salary|pay|why (join|work)|what's in it|rewards?|package)")),
    ("preferred", re.compile(r"(?i)^(preferred|nice[- ]to[- ]have|bonus|desired|desirable|good to have|a plus|extra points|additional (qualifications|skills)|ideal(ly)?|it would be (nice|great))")),
    ("required", re.compile(r"(?i)^((minimum |basic |key |required |essential |mandatory |must[- ]have )?(requirements?|qualifications?|skills?)|what you('ll| will)? (need|bring|have)|what we('re| are) looking for|who you are|you have|your profile|you are|about you|must have|required|essential|skills and (experience|qualifications)|experience and skills|education and experience|candidate profile|ideal candidate|the successful candidate|you should have|to be successful|competencies)")),
    ("duties", re.compile(r"(?i)^(responsibilit|duties|what you('ll| will)? do|key (tasks|duties|responsibilit)|the role|role (overview|description|summary)|about the (role|job|position)|job (description|summary|overview)|your (role|impact|mission|day)|day[- ]to[- ]day|in this role|position (summary|overview)|scope|主要|职责)")),
    ("about", re.compile(r"(?i)^(about (us|the company|the team|our)|who we are|company (overview|description|profile)|our (mission|story|company|team|culture|values)|overview|introduction|why .{2,40}\?)")),
]
HEADING = re.compile(r"^[#*_\s]*([^\n]{2,90}?)[*_\s]*:?$")
STANDARD = re.compile(
    r"(?i)(equal (employment )?opportunity|equal opportunities employer|is an equal|e-?verify|reasonable accommodations?|"
    r"affirmative action|all qualified applicants|without regard to (race|sex|gender|age)|protected (veteran|class)|"
    r"does not discriminate|committed to (diversity|creating an inclusive)|privacy (notice|policy)|"
    r"background check|drug[- ]free|pre-employment|you (can|may|must) apply|click (the )?(apply|here)|"
    r"submit your (cv|resume|application)|please (send|submit|email) your|apply (now|today)|"
    r"successful candidates will be contacted|only shortlisted|\bnot a vacancy\b|we thank all applicants)"
)


def heading_kind(line: str) -> str | None:
    s = line.strip()
    if not s or len(s) > 90 or len(s.split()) > 12:
        return None
    if s.endswith((".", ",", ";")) and not s.endswith(":"):
        return None
    m = HEADING.match(BULLET.sub("", s))
    if not m:
        return None
    title = m.group(1).strip(" -–—:*#_")
    if not title or not (s.endswith(":") or s[0] in "#*_" or title.isupper() or title[0].isupper() or len(title.split()) <= 4):
        return None
    for kind, rx in SECTION_RULES:
        if rx.search(title):
            return kind
    return None


ABOUT_US = re.compile(r"(?i)\b(we are|we're|we have|we help|we believe|we exist|we work|we serve|our (mission|company|team|customers|clients|people|vision|values|culture|solutions|products|platform|story|history|employees|business|brand|world)|founded (in|by)|headquartered|leading (provider|company|global)|world's (leading|largest)|fortune \d+|years of experience in (business|the industry)|is a (global|leading|family|venture)|is the (leading|largest|world))\b")
YOU = re.compile(r"(?i)\b(you|your|candidate|applicant|successful)\b")


@dataclass
class Sentence:
    start: int
    end: int
    text: str
    section: str  # required, preferred, duties, benefits, about, legal, none
    standard: bool  # standard paragraph (equal opportunity, how to apply ...)


def split(text: str) -> list[Sentence]:
    """Sentences with the section they sit in and whether they are standard company text."""
    out: list[Sentence] = []
    section = "none"
    pos = 0
    spans = sentences(text)
    heading_lines: dict[int, str] = {}
    for line in text.split("\n"):
        k = heading_kind(line)
        if k:
            heading_lines[pos] = k
        pos += len(line) + 1
    starts = sorted(heading_lines)
    hi = 0
    for a, b in spans:
        while hi < len(starts) and starts[hi] <= a:
            section = heading_lines[starts[hi]]
            hi += 1
        s = text[a:b]
        is_heading = a in heading_lines
        out.append(Sentence(a, b, s, "none" if is_heading else section, bool(STANDARD.search(s)) or section == "legal"))
    # Company introduction: sentences before the first duties or requirements heading that never talk to "you",
    # and sentences that describe "we" and "our" with no section of their own.
    first = min((p for p, k in heading_lines.items() if k in ("duties", "required", "preferred")), default=None)
    for st in out:
        if st.section == "none" and not YOU.search(st.text) and (ABOUT_US.search(st.text) or (first is not None and st.start < first)):
            st.section = "about"
    return out
