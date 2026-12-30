"""Request counters kept in memory for the monitoring pages (latest 2000 requests). They reset when the API restarts."""
from __future__ import annotations

import threading
import time
from collections import deque

import numpy as np

_recent: deque = deque(maxlen=2000)
_lock = threading.Lock()
STARTED = time.time()


BUCKETS = (25, 50, 100, 250, 500, 1000, 2500, 5000, 15000)   # milliseconds
_counts: dict[tuple[str, str], int] = {}
_hist: dict[str, list[int]] = {}
_sum: dict[str, float] = {}


def record(path: str, status: int, ms: float, route: str | None = None) -> None:
    r = route or "unmatched"   # the route template, never the raw path: ids in paths would make endless label values
    with _lock:
        k = (r, f"{status // 100}xx"); _counts[k] = _counts.get(k, 0) + 1
        h = _hist.setdefault(r, [0] * (len(BUCKETS) + 1)); h[next((i for i, b in enumerate(BUCKETS) if ms <= b), len(BUCKETS))] += 1; _sum[r] = _sum.get(r, 0.0) + ms
    group = "assistant" if "/assistant" in path else "agent" if "/agent" in path else "copilot" if "/copilot" in path else "predict" if "/predict" in path else "resumes" if "/resumes" in path else "auth" if "/auth" in path else "other"
    with _lock: _recent.append((group, status, ms, time.time()))


def summary() -> dict:
    with _lock: rows = list(_recent)
    out: dict = {"since_start_seconds": int(time.time() - STARTED), "requests_kept": len(rows), "groups": {}}
    for g in sorted({r[0] for r in rows}):
        sub = [r for r in rows if r[0] == g]; ms = np.array([r[2] for r in sub])
        out["groups"][g] = {"requests": len(sub), "errors_5xx": sum(r[1] >= 500 for r in sub), "client_errors_4xx": sum(400 <= r[1] < 500 for r in sub), "median_ms": round(float(np.median(ms)), 1), "p95_ms": round(float(np.percentile(ms, 95)), 1)}
    return out


def prometheus(extra: dict[str, float] | None = None) -> str:
    """Prometheus text format: request counts by route and status class, a latency histogram by route, uptime, and any extra gauges."""
    esc = lambda x: x.replace("\\", "\\\\").replace('"', '\\"')  # noqa: E731
    out = ["# TYPE careerpulse_requests_total counter"]
    with _lock:
        for (r, c), n in sorted(_counts.items()): out.append(f'careerpulse_requests_total{{route="{esc(r)}",status="{c}"}} {n}')
        out.append("# TYPE careerpulse_request_ms histogram")
        for r, h in sorted(_hist.items()):
            cum = 0
            for b, n in zip(BUCKETS, h, strict=False): cum += n; out.append(f'careerpulse_request_ms_bucket{{route="{esc(r)}",le="{b}"}} {cum}')
            out.append(f'careerpulse_request_ms_bucket{{route="{esc(r)}",le="+Inf"}} {sum(h)}'); out.append(f'careerpulse_request_ms_sum{{route="{esc(r)}"}} {round(_sum[r], 1)}'); out.append(f'careerpulse_request_ms_count{{route="{esc(r)}"}} {sum(h)}')
    out += ["# TYPE careerpulse_uptime_seconds gauge", f"careerpulse_uptime_seconds {int(time.time() - STARTED)}"]
    for k, v in (extra or {}).items(): out += [f"# TYPE {k} gauge", f"{k} {v}"]
    return "\n".join(out) + "\n"
