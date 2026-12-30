"""Readable employer names for job boards known only by their address ('oldcastlebuildingenvelope' -> 'Oldcastle Building Envelope').

First choice: the name as the employer's own ads spell it. Otherwise the address is cut into words that the ads use; nothing is guessed beyond the address itself.
"""
import math
import re
from collections import Counter

from india_open_apply import squash

W = r"[A-Z0-9][\w'’.+-]*"
SEQ = re.compile(rf"\b{W}(?:(?: ?& ?| and | of | the | |, )(?:{W})){{0,6}}")
LINK = re.compile(r"https?://\S+|\S+@\S+|\bwww\.\S+")
TAIL = re.compile(r"(com|llc|llp|inc|ltd|corp|co|hq|st|us|usa|na|careers?|jobs?|external|hiring|company|group|ai|io|org|recruiting|talent|team|openings|\d+)+$")
SMALL = {"of", "and", "the", "for", "at", "in"}


def in_ads(slug, texts):
    """the longest capitalised phrase in the ads that is the address, or the address without an ending such as 'com' or 'llc'"""
    s, hits = squash(slug), Counter()
    for t in texts:
        for m in SEQ.findall(LINK.sub(" ", t)):
            w = re.split(r"(?<=\S)(?=[ ,])", m)
            for i in range(len(w)):
                for j in range(i + 1, len(w) + 1):
                    c = "".join(w[i:j]).strip(" ,.-")
                    q = squash(c)
                    if len(q) >= 5 and s.startswith(q) and (q == s or TAIL.fullmatch(s[len(q):])):
                        hits[c] += 1
    if not hits:
        return ""
    longest = max(len(squash(h)) for h in hits)
    return next(h for h, _ in hits.most_common() if len(squash(h)) == longest)


def vocabulary(texts):
    """how many ads use each word"""
    return Counter(w for t in texts for w in set(re.findall(r"[a-z]{2,}", t.lower())))


def cut(slug, texts, vocab):
    """the address cut into words; empty if it has pieces that no ad uses as a word (short ones are often one brand word, such as Truebill)"""
    s = re.sub(r"\d+$", "", squash(slug))
    s = re.sub(r"(?<=\w{5})(?:com|llc|inc|ltd|careers|jobs|external)$", "", s)
    if len(s) < 10 or not s.isalpha():
        return ""
    own = Counter(w for t in texts for w in re.findall(r"\b[A-Z][A-Za-z]{2,}", LINK.sub(" ", t)))
    mine = Counter({w.lower(): n for w, n in own.items()})
    total = sum(vocab.values())
    best = [(0.0, ())] + [None] * len(s)
    for j in range(1, len(s) + 1):
        for i in range(max(0, j - 18), j):
            w = s[i:j]
            if best[i] is None or not (w in SMALL and i or len(w) >= 4 and (vocab[w] >= 5 or mine[w] >= 2) or len(w) == 3 and (vocab[w] >= 300 or mine[w] >= 3)):
                continue
            score = best[i][0] + math.log((vocab[w] + 200 * min(mine[w], 5) + 1) / total)
            if best[j] is None or score > best[j][0]:
                best[j] = score, (*best[i][1], w)
    if best[-1] is None or len(best[-1][1]) < 2:
        return ""
    spelling = {w.lower(): w for w, _ in reversed(own.most_common())}
    return " ".join(w if w in SMALL and n else spelling[w] if w in spelling and mine[w] >= 2 else w.capitalize() for n, w in enumerate(best[-1][1]))


def readable(slug, texts, vocab):
    return in_ads(slug, texts) or ("" if re.search(r"[-_ .]", slug.strip()) else cut(slug, texts, vocab))
