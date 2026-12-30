"""US jobs seen in the last month in the Open-Apply snapshots, with the employer's ad text -> reports/usa_jobs/usa_real_ads.csv

Usage: usa_month_jobs.py FOLDER [first date]   (replaces usa_open_apply.main, which kept only jobs listed in the newest three days)
Jobs still listed whose text was given only in an older snapshot take it from there.
Three passes, so that the ad texts never sit in memory together: which file holds each job's newest text; clean each text once, on disk; merge and write.
"""
import csv
import datetime
import functools
import hashlib
import html
import json
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq
from board_names import readable, vocabulary
from collect_pk_portals import scrub
from india_open_apply import BANNED, BOARD_WORDS, NEWEST, names, nice_name, squash
from skill_gaps import add_skills
from skills_vocab import skills
from uk_open_apply import COLS
from usa_open_apply import in_us, norm, places, spelled
from usa_tidy import NOT_A_JOB, TEST_BOARD
from user_list_companies import ROOT, key, no_staff_names

from ingestion.core.models import clean_text

FIELDS = "id source_slug title apply_url description_html employment_type locations posted_at salary_min salary_max salary_currency salary_period".split()


DROP = re.compile(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->|<!doctype[^>]*>")
END = re.compile(r"(?i)</(?:p|div|li|ul|ol|h[1-4]|tr)\s*>|</?br\b[^>]*>")
TAG = re.compile(r"</?[A-Za-z][^>]*>")


def quick_text(raw):
    """same result as ingestion.core.models.html_to_text on job ads, about five times faster (see tests/test_usa_month.py)"""
    raw = html.unescape(raw or "") if "&lt;" in (raw or "") else raw or ""
    text = html.unescape(TAG.sub("", END.sub("\n", DROP.sub("", raw))))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(clean_text(x) for x in text.splitlines())).strip()


def look(f):
    """(file name, {job id: has text} for US jobs, boards read)"""
    pf, ids, boards = pq.ParquetFile(f), {}, set()
    for g in range(pf.num_row_groups):
        t = pf.read_row_group(g, columns=["id", "source_slug", "locations", "description_html"])
        boards |= set(t["source_slug"].to_pylist())
        long = pc.greater(pc.utf8_length(pc.fill_null(t["description_html"], "")), 80).to_pylist()
        for i, loc, ok in zip(t["id"].to_pylist(), t["locations"].to_pylist(), long):
            if any(x and in_us(x) for x in loc or []):
                ids[i] = ok
    return f.stem, ids, boards


def older_text(a):
    """which of the wanted jobs have their ad text in this older file"""
    f, wanted = a
    want, pf, found = wanted_ids(wanted), pq.ParquetFile(f), []
    for g in range(pf.num_row_groups):
        ids = pf.read_row_group(g, columns=["id"]).column(0).to_pylist()
        keep = [n for n, i in enumerate(ids) if i in want]
        if keep:
            text = pf.read_row_group(g, columns=["description_html"]).column(0)
            if text.null_count < len(text):
                long = pc.greater(pc.utf8_length(pc.fill_null(text, "")), 80).to_pylist()
                found += [ids[n] for n in keep if long[n]]
    return f.stem, found


@functools.lru_cache(maxsize=1)
def wanted_ids(path):
    return frozenset(json.loads(Path(path).read_text("utf-8")))


def clean(a):
    """finished rows of the jobs whose newest text is in this part of this file, written beside it; returns facts without the text, and samples for employer names"""
    f, g, ids = a
    pf, facts, samples = pq.ParquetFile(f), [], defaultdict(list)
    f = f.with_suffix(f".{g}.usa.jsonl")
    with f.open("wb") as out:
        keep = [n for n, i in enumerate(pf.read_row_group(g, columns=["id"]).column(0).to_pylist()) if i in ids]
        for r in pf.read_row_group(g, columns=FIELDS).take(keep).to_pylist() if keep else ():
            board = r["source_slug"].split("/")[0]
            if len(samples[board]) < 2:
                samples[board].append(quick_text(r["description_html"])[:6000])
            text = quick_text(r["description_html"].replace("&amp;#xa;", "\n").replace("&#xa;", "\n"))
            where = places(r["locations"])
            if len(text) < 200 or not where or NOT_A_JOB.search(r["title"] or "") or squash(board) in BANNED | TEST_BOARD:
                continue
            pay = f"{r['salary_currency'] or ''} {r['salary_min']:,.0f} - {r['salary_max'] or r['salary_min']:,.0f} per {(r['salary_period'] or 'period not stated').lower()}".strip() if r["salary_min"] else ""
            row = scrub(dict(job_title=no_staff_names(r["title"].strip()), description=text, skills="; ".join(skills(r["title"] + "\n" + text)[:15]), employment_type=r["employment_type"] or "", pay_in_list=pay, posted_at=str(r["posted_at"] or "")[:10], job_url=r["apply_url"]))
            facts.append((r["id"], r["source_slug"], row["job_title"], where, row["job_url"], hashlib.md5(re.sub(r"\W+", "", text.lower()).encode()).digest(), out.tell()))
            out.write(json.dumps(row, ensure_ascii=False).encode() + b"\n")
    return f, facts, dict(samples)


def main(folder, first="2026-11-25"):
    csv.field_size_limit(10**9)
    t0, c = time.time(), Counter()
    say = lambda *a: print(f"[{time.time() - t0:.0f}s]", *a, flush=True)  # noqa: E731
    files = [f for f in sorted(Path(folder).glob("*.parquet")) if f.stem[:10] >= first]
    last, text_in, read = {}, {}, {}
    with ProcessPoolExecutor(5) as pool:
        for stem, ids, boards in pool.map(look, files):  # oldest to newest
            day, src = stem.split("_")
            read |= {(src, b): day for b in boards}
            for i, ok in ids.items():
                last[i] = day
                if ok:
                    text_in[i] = stem
        say(len(last), "US job ids since", first, "|", len(text_in), "with ad text")
        # jobs still listed whose text was given only in an older file
        newest = datetime.date.fromisoformat(NEWEST)
        need = [i for i, day in last.items() if i not in text_in and (newest - datetime.date.fromisoformat(day)).days <= 3]
        wanted = Path(folder) / "usa_wanted.tmp"
        wanted.write_text(json.dumps(need), "utf-8")
        older = [f for f in sorted(Path(folder).glob("*.parquet"), reverse=True) if f.stem[:10] < first and f.stat().st_size > 3 * 10**6]
        for stem, found in pool.map(older_text, [(f, str(wanted)) for f in older]):  # newest to oldest
            for i in found:
                text_in.setdefault(i, stem)
        wanted.unlink()
        files += older
        say(len(need), "listed jobs had no text in this period; found in older files:", sum(i in text_in for i in need))
        by_file = defaultdict(set)
        for i, s in text_in.items():
            by_file[s].add(i)
        facts, samples = [], defaultdict(list)
        for f, fs, sm in pool.map(clean, [(f, g, by_file[f.stem]) for f in sorted(files, key=lambda f: -len(by_file[f.stem])) if by_file[f.stem] for g in range(pq.ParquetFile(f).num_row_groups)]):
            facts += [(f, *x) for x in fs]
            for b, h in sm.items():
                samples[b] = (samples[b] + h)[:6]
        say(len(facts), "ads cleaned")
        known = names()
        todo = [b for b in samples if squash(b) not in known]
        own = dict(zip(todo, pool.map(spelled, todo, [samples[b] for b in todo], chunksize=50)))
    vocab = vocabulary(t for v in samples.values() for t in v)
    own |= {b: readable(b, samples[b], vocab) for b in todo if not own.get(b)}
    say(sum(map(bool, own.values())), "of", len(todo), "employers named from their own ads")
    company = {b: BOARD_WORDS.sub("", n).strip() or n for b in {x[2].split("/")[0] for x in facts} for n in [known.get(squash(b)) or known.get(re.sub(r"\d+$", "", squash(b))) or own.get(b) or nice_name(b)]}
    (ROOT / "data/reference/usa_names_from_address.txt").write_text("\n".join(sorted(b for b in company if not (known.get(squash(b)) or own.get(b)))), "utf-8")
    abroad, held = set(), set()
    for p in (ROOT / "reports").glob("*_jobs/*_real_ads.csv"):
        if "usa_jobs" not in str(p):
            with p.open(encoding="utf-8-sig") as src:
                abroad |= {r["job_url"] for r in csv.DictReader(src)}
    with (ROOT / "reports/global_jobs/global_jobs.csv").open(encoding="utf-8-sig") as src:
        held = {(key(r["company"]), re.sub(r"\W+", " ", r["job_title"].lower()).strip()) for r in csv.DictReader(src) if r["data_type"] != "ai_generated"}
    new = datetime.date.fromisoformat(NEWEST)

    def state(x):
        day, src = last[x[1]], x[0].name.split("_")[1].split(".")[0]
        return 0 if (new - datetime.date.fromisoformat(day)).days <= 3 else 2 if read[src, x[2]] > day else 1

    facts = sorted(((state(x), *x) for x in facts), key=lambda x: x[0])  # when repeats are merged, the open one stays
    chosen, first_by, spots = [], {}, {}
    for st, f, i, slug, title, where, url, digest, at in facts:
        co = company[slug.split("/")[0]]
        k = key(co), re.sub(r"\W+", " ", title.lower()).strip()
        if squash(co) in BANNED:
            c["left out: employer bans copying"] += 1
            continue
        if k in held or url in abroad:
            c["already held in another file"] += 1
            continue
        ks = (*k, tuple(sorted(map(norm, where)))), (*k, digest), url
        if n := next((first_by[x] for x in ks if x in first_by), None):
            c["repeats merged"] += 1
            if chosen[n - 1][0] == st:
                spots[n] = list(dict.fromkeys(spots[n] + where))
            continue
        chosen.append((st, f, at, co, last[i]))
        spots[len(chosen)] = where
        for x in ks:
            first_by[x] = len(chosen)
    say(len(chosen), "different jobs")
    order = sorted(range(len(chosen)), key=lambda n: chosen[n][3].lower())
    handles = {f: f.open("rb") for f in {x[1] for x in chosen}}
    dst, batch, employers = ROOT / "reports/usa_jobs/usa_real_ads.csv", [], Counter()
    with dst.with_suffix(".new").open("w", newline="", encoding="utf-8-sig") as out:
        w = csv.DictWriter(out, COLS)
        w.writeheader()

        def flush():
            add_skills([r for r in batch if not r["skills"]])
            c["blank"] += sum(not (r["skills"] and r["description"] and r["company"]) for r in batch)
            w.writerows(batch)
            batch.clear()

        for n in order:
            st, f, at, co, day = chosen[n]
            handles[f].seek(at)
            r = json.loads(handles[f].readline())
            batch.append(r | dict(data_type="real ad" if st < 2 else "real ad, no longer listed (closed)", company=co, location="; ".join(spots[n + 1])[:400], source="open_apply_" + f.name.split("_")[1].split(".")[0], skills_source="",
                                  may_be_closed=(f"listed on {day}", f"seen {day}, not rechecked since", f"no longer listed; last seen {day}")[st]))
            c[("open", "not rechecked", "closed")[st]] += 1
            employers[co] += 1
            if len(batch) >= 5000:
                flush()
        flush()
    for h in handles.values():
        h.close()
    dst.with_suffix(".new").replace(dst)
    for f in {x[1] for x in facts}:
        f.unlink(missing_ok=True)
    say(len(chosen), "jobs", len({key(x) for x in employers}), "companies", dict(c))
    print(employers.most_common(30))


if __name__ == "__main__":
    main(*sys.argv[1:])
