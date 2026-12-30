"""Validation agent logic as a pure function so it can be tested by planting faults. Checks: evidence exists, every number is found in the claim's own evidence,
ad links match the warehouse and are not closed, freshness, and simple consistency rules on the evidence itself. Failing claims are removed, never repaired."""
from __future__ import annotations

import json
import re
from datetime import date

from data_platform.warehouse.load import connect

NUM = re.compile(r"(?<![\w.])\d[\d,]*\.?\d*")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d+ days? ago\b|\btop \d+\b|\bPriority \d+\b|\b#\d+\b", re.I)
FRESH_DAYS = 90


def _numbers(obj) -> list[float]:
    out: list[float] = []
    def walk(x):
        if isinstance(x, bool): return
        if isinstance(x, (int, float)): out.append(float(x))
        elif isinstance(x, str):
            for m in NUM.findall(x):
                try: out.append(float(m.replace(",", "")))
                except ValueError: pass
        elif isinstance(x, dict):
            for v in x.values(): walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x: walk(v)
    walk(obj); return out


def _found(v: float, pool: list[float], percent: bool = False) -> bool:
    """A percent in the text (63.6%) must match a share in the evidence times 100, to one decimal; any other number must match a value in the evidence (rounding to a whole number allowed)."""
    for e in pool:
        if percent:
            if abs(v - e * 100) <= 0.051 or abs(v - e) <= 0.051:
                return True
        elif abs(v - e) <= 0.051 or (abs(e) >= 100 and abs(v - round(e)) < 0.01):
            return True
    return False


def claim_numbers(text: str) -> list[tuple[float, bool]]:
    t = DATE.sub(" ", re.sub(r"https?://\S+", " ", text)); out = []   # links are checked against the warehouse instead
    for m in re.finditer(r"(?<![\w.])(\d[\d,]*\.?\d*)(\s?%)?", t):
        try: out.append((float(m.group(1).replace(",", "").rstrip(".")), bool(m.group(2))))
        except ValueError: pass
    return out


def consistency(ev: dict) -> list[str]:
    """Rules on one evidence record (its tool data). Returns problems."""
    bad = []
    for r in (ev.get("data", {}) or {}).get("rows", []) if isinstance(ev.get("data"), dict) else []:
        if not isinstance(r, dict): continue
        if {"real_ads", "open_ads", "not_known_closed_ads", "closed_ads"} <= r.keys() and r["open_ads"] + r["not_known_closed_ads"] + r["closed_ads"] != r["real_ads"]:
            bad.append(f"ad counts do not add up for {r.get('country')}")
        if "share_of_ads_read" in r and not 0 <= r["share_of_ads_read"] <= 1:
            bad.append("a share is outside 0..1")
        if {"p25", "median", "p75"} <= r.keys() and not r["p25"] <= r["median"] <= r["p75"]:
            bad.append("pay quartiles are out of order")
    return bad


def validate(claims: list[dict], evidence: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """claims: {text, evidence:[ids], kind, ad_key?, url?, items?}. Returns (kept, issues)."""
    kept, issues = [], []
    ads = {}
    keys = [c["ad_key"] for c in claims if c.get("ad_key")]
    if keys:
        with connect() as conn:
            for r in conn.execute("SELECT ad_key, state, job_url, posted_date FROM wh.fact_job_ads WHERE ad_key = ANY(%s)", (keys,)).fetchall():
                ads[r[0]] = r
    bad_ev = {i for i, e in evidence.items() if consistency(e)}
    for c in claims:
        why = None; ids = c.get("evidence") or []
        if c.get("kind") == "refusal":
            if not ids or any(i not in evidence for i in ids): why = "refusal without evidence"
        elif not ids:
            why = "no evidence id"
        elif any(i not in evidence for i in ids):
            why = "evidence id does not exist"
        elif any(i in bad_ev for i in ids):
            why = "evidence fails a consistency rule: " + "; ".join(consistency(evidence[next(i for i in ids if i in bad_ev)]))
        else:
            pool = _numbers([evidence[i].get("data") for i in ids] + [evidence[i].get("evidence") for i in ids])
            ev_text = json.dumps([evidence[i].get("data") for i in ids], default=str).lower()
            miss = [n for n, pc in claim_numbers(c["text"]) if not _found(n, pool, pc)]
            if miss and c.get("kind") != "refusal":
                why = f"number not in evidence: {miss[0]:g}"
            elif any(str(x).lower() not in ev_text for x in c.get("items", [])):
                why = "listed item not in evidence"
            elif c.get("ad_key"):
                r = ads.get(c["ad_key"])
                if r is None: why = "ad does not exist"
                elif r[1] == "closed": why = "ad is closed"
                elif c.get("url") != r[2]: why = "link does not match the warehouse"
                else:
                    age = (date.today() - r[3]).days if r[3] else None
                    if age is None or age > FRESH_DAYS:
                        c = {**c, "stale": True}; issues.append({"claim": c["text"][:80], "issue": "stale", "level": "warning"})
        if why:
            issues.append({"claim": c["text"][:80], "issue": why, "level": "removed"})
        else:
            kept.append(c)
    return kept, issues
