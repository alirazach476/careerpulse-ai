"""Read the user's hand-copied city job lists (Glassdoor/<city>.txt): company, job title, place only; ratings are ignored."""
import re
import unicodedata

from user_list_companies import ROOT, key

DIR = ROOT / "Glassdoor"
CITIES = ("lahore", "islamabad", "karachi", "multan", "rawalpindi", "sialkot", "quetta", "abbotabad", "azad kashmir")
PROMO = {"See your list", "Get a list of jobs made just for you.", "Search smarter, not harder", "X", "Easy Apply"}


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def parse(text):
    """The blank line sits between the company (with an optional rating) and the title."""
    L = [re.sub(r"\s+", " ", x.replace("\u200b", "")).strip() for x in text.splitlines()]
    out, odd = [], []
    for i, x in enumerate(L):
        if x or i == 0 or i + 2 >= len(L) or L[i + 1] in PROMO:
            continue
        j = i - 1
        if re.fullmatch(r"[1-5]\.\d", L[j]):
            j -= 1
        co, title, place = L[j], L[i + 1], L[i + 2]
        if not co or co in PROMO or not title or not place or place in PROMO:
            odd.append((co, title, place))
            continue
        out.append((co, title, plain(place)))
    return out, odd


def load():
    rows, odd, n = {}, [], 0
    for f in sorted(DIR.glob("*.txt")):
        c = plain(f.stem).lower()
        if c not in CITIES:
            continue
        got, bad = parse(f.read_text("utf-8-sig"))
        n += len(got)
        odd += bad
        for co, t, p in got:
            rows.setdefault((key(co), re.sub(r"\W+", " ", t.lower()).strip(), p.lower()), (co, t, p, c))
        print(c, len(got), "listings", len(bad), "unread")
    return list(rows.values()), odd, n


if __name__ == "__main__":
    import csv
    from collections import Counter
    csv.field_size_limit(10**9)
    R, odd, n = load()
    print(n, "->", len(R), "different |", "companies", len({key(r[0]) for r in R}), "| odd", odd[:12])
    print(Counter(r[2] for r in R).most_common(45))
    b = list(csv.DictReader(open(ROOT / "reports/pk_jobs/pakistan_jobs_combined.csv", encoding="utf-8-sig")))
    norm = lambda t: re.sub(r"\W+", " ", t.lower()).strip()  # noqa: E731
    H = {(key(r["company"]), norm(r["job_title"])): r["data_type"] for r in b}
    C = {key(r["company"]) for r in b}
    print("already held title+company", sum((key(r[0]), norm(r[1])) in H for r in R), Counter(H[(key(r[0]), norm(r[1]))] for r in R if (key(r[0]), norm(r[1])) in H), "| companies known", len({key(r[0]) for r in R} & C))
    W = Counter()
    for r in R:
        w = re.findall(r"[a-z#+.]+", r[1].lower())
        W.update(set(w) | {" ".join(p) for p in zip(w, w[1:])})
    print([(k, c) for k, c in W.most_common(330) if len(k) > 3])
    from us_role_texts import RULES
    rx = [(re.compile(p, re.I), r) for p, r, *_ in RULES]
    m = Counter(next((r for p, r in rx if p.search(t)), "NONE") for _, t, *_ in R)
    print(m.most_common(12))
    print("NONE:", " / ".join(t for _, t, *_ in R if not any(p.search(t) for p, _ in rx))[:3500])
