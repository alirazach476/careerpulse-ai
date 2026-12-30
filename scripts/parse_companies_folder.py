"""Parse companies/*.txt (ChatGPT-written notes) into one labelled table.

The descriptions and skills are ChatGPT's wording, never the employer's text, so the output
stays separate from the real-ads dataset.
"""
import csv
import glob
import json
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
OUT = "reports/pk_jobs"
AD = re.compile(r"actual|recently advertised|currently (listed|advertised|open)|current (vacanc|opening|job)|"
                r"confirmed (vacanc|job|position|opening)|verified (vacanc|job|position|opening|recruit)|"
                r"listed on|advertised|recent (listing|job|vacanc)|live (job|vacanc)|open position", re.I)
OLD = re.compile(r"historical|previous(ly)?|expired|closed|no longer|past ", re.I)
PROFILE = re.compile(r"\bnot (a |an |all )?(\w+ )?(verified|confirmed|current|active|individual)|inferred|representative|"
                     r"suggested|potential|reconstructed|role profile|job profile|additional|relevant|"
                     r"catalogue|typical|unverified|illustrative", re.I)
LINK = re.compile(r"\]\((https?://[^)\s]+)\)")
SKIP_LINK = re.compile(r"google\.com/s2|openai\.com")
BAD_TITLE = re.compile(r"compan|dataset|summary|source|recommend|categor|official|field|careerpulse|overview|"
                       r"^(jobs?|skills?|description|profile|note|important|location)s?$|jobs$", re.I)


def clean(s):
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"&#x20;|<br\s*/?>", " ", s)
    s = re.sub(r"\\([^\w\s])", r"\1", s).replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", s).strip(" *_")


def links(s):
    return [re.sub(r"[?&]utm_source=chatgpt\.com", "", u) for u in LINK.findall(s) if not SKIP_LINK.search(u)]


def label(body, section, sec_text, intro):
    """Most specific statement wins: the job's own text, its section title, the section's note, then the file intro."""
    for t in (body, section, sec_text, intro):
        if PROFILE.search(t):
            return "ChatGPT role profile"
        if OLD.search(t):
            return "old ad, per ChatGPT"
        if AD.search(t):
            return "ad seen by ChatGPT"
    return "not stated"


DESC = re.compile(r"^[\s*_]*(?:job |role )?(?:description|summary)s?[\s*_]*(?::|$)[\s*_]*(.*)", re.I)
SKILL = re.compile(r"^[\s*_]*(?:\w+ (?:and |& )?){0,2}skills[\s*_]*(?::|$)[\s*_]*(.*)", re.I)
META = re.compile(r"^[\s*_]*(location|experience|department|status|type|employment|qualification|education|vacancy|deadline|"
                  r"source|category|posted|level|city|salary|industry|company)\b[^:]{0,25}:", re.I)
HEAD = re.compile(r"^\s*(#{1,6}\s|\*\*[^*]+\*\*\s*$|\d+[.)]\s+\S)")
BUL = re.compile(r"^\s*[-*•]\s+")


def ttl(s):  # heading text without numbering
    s = re.sub(r"(?i)^[\s*#]*job title:\s*", "", s)
    return clean(re.sub(r"^[#\s*]*(?:\d+[.)\\]+\s*|[A-Z]\.\s+)*", "", s))


def cells_of(ln):
    if ln.lstrip().startswith("|"):
        return [clean(c) for c in re.split(r"(?<!\\)\|", ln.strip().strip("|"))]
    if "\t" in ln:
        return [clean(c) for c in ln.split("\t")]
    c = re.split(r"\s{2,}", ln.strip())
    return [clean(x) for x in c] if len(c) >= 3 else None


def parse(path):
    lines = [x for x in open(path, encoding="utf-8", errors="replace").read().replace("&#x20;", " ").splitlines()
             if x.strip() and x.strip() not in ("[image]",)]
    company = os.path.basename(path)[:-4]
    descs = [i for i, x in enumerate(lines) if DESC.match(x) and not cells_of(x)]
    owner = {}
    for i in descs:
        for j in range(i - 1, max(i - 9, -1), -1):
            if META.match(lines[j]) or BUL.match(lines[j]):
                continue
            if HEAD.match(lines[j]) or j == i - 1:
                owner[j] = i
                break
    rows, sec, sec_text, intro, header = [], "", "", "", None
    i = 0
    while i < len(lines):
        ln = lines[i]
        if i in owner:
            title, d = ttl(ln), owner[i]
            meta = " ".join(lines[i + 1:d])
            j, desc, sk = d + 1, [DESC.match(lines[d])[1]], []
            while j < len(lines) and not SKILL.match(lines[j]) and j not in owner and not re.match(r"#{1,6}\s", lines[j]) and j - d < 14:
                desc.append(BUL.sub("", lines[j]))
                j += 1
            if j < len(lines) and SKILL.match(lines[j]):
                first = SKILL.match(lines[j])[1]
                j += 1
                if first.strip():
                    sk = re.split(r"[,;](?![^(]*\))", first)
                while j < len(lines) and BUL.match(lines[j]):
                    sk.append(BUL.sub("", lines[j]))
                    j += 1
                if not sk and j < len(lines) and j not in owner and not HEAD.match(lines[j]):
                    sk = re.split(r"[,;·](?![^(]*\))", lines[j])
                    j += 1
            tail = []
            while j < len(lines) and j not in owner and not re.match(r"#{1,6}\s", lines[j]) and not lines[j].lstrip().startswith("|") and len(tail) < 4:
                tail.append(lines[j])
                j += 1
            sk = [clean(x).rstrip(".") for x in sk if clean(x)]
            if title and sk and not BAD_TITLE.search(title) and len(title) < 110:
                own = meta + " " + " ".join(tail)
                rows.append([company, title, clean(" ".join(desc)), sk, sec, links(own), label(clean(own), sec, sec_text, intro)])
            i, header = j, None
            continue
        c = cells_of(ln)
        if c:
            if header is None or any(re.fullmatch(r"(job |role )?(title|position|role)s?", x, re.I) for x in c):
                header = [x.lower() for x in c]
            elif not re.match(r"^[\s|:-]+$", ln):
                pick = lambda rx: next((n for n, x in enumerate(header) if re.search(rx, x)), None)  # noqa: E731
                t = pick(r"title|position|^role|^job$|vacancy|profile")
                de, s = pick(r"descri|responsib|what|summary"), pick(r"skill|requirement")
                if t is not None and t < len(c) and c[t] and (de is not None or s is not None):
                    get = lambda n: c[n] if n is not None and n < len(c) else ""  # noqa: E731
                    other = " ".join(x for n, x in enumerate(c) if n not in (t, de, s))
                    sk = [x.strip().rstrip(".") for x in re.split(r"[,;](?![^(]*\))", get(s)) if x.strip()]
                    rows.append([company, ttl(c[t]), get(de), sk, sec, links(ln), label(other, sec, sec_text, intro)])
        elif HEAD.match(ln) and (ln.startswith("#") or len(ln) < 90):
            sec, sec_text, header = ttl(ln), "", None
        else:
            header = None
            sec_text += " " + clean(ln)
            if not rows:
                intro += " " + clean(ln)
        i += 1
    return rows


files = sorted(glob.glob("companies/*.txt"))
allrows, none = [], []
for f in files:
    r = parse(f)
    seen, keep = set(), []
    for x in r:
        if x[1].lower() not in seen:
            seen.add(x[1].lower())
            keep.append(x)
    allrows += keep
    if not keep:
        none.append(os.path.basename(f))
with open(f"{OUT}/companies_folder_roles.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh)
    w.writerow(["company", "job_title", "description", "skills", "label", "section_in_file", "link_in_file"])
    for c, t, d, s, sec, u, lab in allrows:
        w.writerow([c, t, d, "; ".join(s), lab, sec, " ".join(u)])
print(len(files), "files", len(allrows), "roles", Counter(r[6] for r in allrows))
print("with link", sum(bool(r[5]) for r in allrows), "no desc", sum(not r[2] for r in allrows), "no skills", sum(not r[3] for r in allrows))
print("files with none:", none)
json.dump(none, open("reports/company_registry/folder_none.json", "w"))
