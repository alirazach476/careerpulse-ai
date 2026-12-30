"""Latency and load benchmark against a running API. Usage: python scripts/ops/benchmark.py http://127.0.0.1:8001 [seconds]
Start the API for it with RATE_LIMIT_DEFAULT=100000 (the normal 240 per minute limit would stop the load test). Writes reports/ops/benchmark.json with the machine description."""
from __future__ import annotations

import json
import platform
import statistics
import sys
import threading
import time
from pathlib import Path

import httpx
import psutil

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8001"; SECS = int(sys.argv[2]) if len(sys.argv) > 2 else 15
CASES = {
    "health": ("GET", "/healthz", None),
    "overview (cube)": ("GET", "/api/v1/analytics/overview", None),
    "skills demand": ("GET", "/api/v1/analytics/skills?country=United%20States", None),
    "jobs list, 1 filter": ("GET", "/api/v1/jobs?country=Canada&page_size=15", None),
    "jobs list, title + skill filter": ("GET", "/api/v1/jobs?q=analyst&skills=SQL&country=United%20States&page_size=15", None),
    "job detail": ("GET", "/api/v1/jobs/1555064", None),
    "companies search": ("GET", "/api/v1/companies?search=google", None),
    "keyword search": ("POST", "/api/v1/jobs/search", {"query": "data analyst", "mode": "keyword", "limit": 10}),
    "semantic search": ("POST", "/api/v1/jobs/search", {"query": "analyst who builds dashboards", "mode": "semantic", "limit": 10}),
    "copilot question": ("POST", "/api/v1/copilot/ask", {"question": "Which skills are asked for most in data analyst ads in the United States?"}),
    "salary estimate": ("POST", "/api/v1/predict/salary", {"title": "Senior Data Scientist", "job_field": "Data and AI", "job_level": "Senior", "skills": ["Python", "SQL"]}),
}


def once(c: httpx.Client, m: str, p: str, b) -> tuple[float, int]:
    t = time.perf_counter(); r = c.request(m, BASE + p, json=b, timeout=120); return (time.perf_counter() - t) * 1000, r.status_code


def pct(x: list[float], q: float) -> float:
    return round(sorted(x)[min(len(x) - 1, int(len(x) * q))], 1)


def main() -> None:
    out: dict = {"machine": {"cpu": platform.processor(), "logical_cores": psutil.cpu_count(), "ram_gb": round(psutil.virtual_memory().total / 2**30, 1), "os": platform.platform(), "python": platform.python_version(),
                             "note": "API, PostgreSQL (in Docker) and the load generator share one laptop"}, "single_user": {}, "load": {}}
    with httpx.Client() as c:
        for name, (m, p, b) in CASES.items():
            once(c, m, p, b)   # warm-up, not counted
            xs, codes = [], []
            for _ in range(15): ms, s = once(c, m, p, b); xs.append(ms); codes.append(s)
            out["single_user"][name] = {"median_ms": round(statistics.median(xs), 1), "p95_ms": pct(xs, 0.95), "max_ms": round(max(xs), 1), "non_200": sum(s != 200 for s in codes), "runs": len(xs)}
            print(name, out["single_user"][name], flush=True)
    mix = [CASES[k] for k in ("overview (cube)", "jobs list, 1 filter", "jobs list, title + skill filter", "job detail", "companies search", "keyword search")]
    for conc in (4, 16):
        lat: list[float] = []; bad = [0]; stop = time.time() + SECS; lock = threading.Lock()

        def worker(i: int) -> None:
            with httpx.Client() as c:
                k = i
                while time.time() < stop:
                    m, p, b = mix[k % len(mix)]; k += 1
                    try: ms, s = once(c, m, p, b)
                    except Exception: ms, s = 0.0, 599  # noqa: BLE001
                    with lock:
                        lat.append(ms)
                        if s != 200: bad[0] += 1
        ts = [threading.Thread(target=worker, args=(i,)) for i in range(conc)]; t0 = time.time(); [t.start() for t in ts]; [t.join() for t in ts]
        out["load"][f"{conc} concurrent users, mixed reads, {SECS}s"] = {"requests": len(lat), "per_second": round(len(lat) / (time.time() - t0), 1), "median_ms": round(statistics.median(lat), 1), "p95_ms": pct(lat, 0.95), "p99_ms": pct(lat, 0.99), "errors": bad[0]}
        print(conc, out["load"][f"{conc} concurrent users, mixed reads, {SECS}s"], flush=True)
    for pr in psutil.process_iter(["pid", "cmdline", "memory_info"]):
        if pr.info["cmdline"] and "uvicorn" in " ".join(pr.info["cmdline"]) and str(BASE.rsplit(":", 1)[-1]) in " ".join(pr.info["cmdline"]): out["api_process_memory_mb"] = round(pr.info["memory_info"].rss / 2**20)
    Path("reports/ops").mkdir(parents=True, exist_ok=True); Path("reports/ops/benchmark.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
