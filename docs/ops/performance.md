# Performance

All numbers come from `reports/ops/benchmark.json` (`python scripts/ops/benchmark.py http://127.0.0.1:8001 15`). Start the API for it with `RATE_LIMIT_DEFAULT=100000 PREWARM_COUNTRIES=`.

## Conditions (read before trusting any number)
One Windows laptop, 15.7 GB RAM, API, Postgres (Docker, pgvector) and the load generator all on the same machine, with other programs open. At the final run only 3.2 GB RAM was free, so the machine was swapping. Earlier quiet runs were several times faster. Treat these as a worst case on a laptop, not as production figures.

## Changes made
| Item | Before | After (quiet run) |
|---|---|---|
| Jobs list, country filter | 416 ms | about 13 ms (migration 0009 indexes) |
| Jobs list, title + skill filter | 270 ms (526 in a bad intermediate) | about 30 to 90 ms |
| Unknown country / job field / level | full scan | empty page at once |
| 16 parallel keyword searches | 503 (shared memory full) | no errors; keyword search limited to 3 at once |

## Final run (memory-starved, single-user median / p95)
health 6.6 / 7.7 ms; overview 10 / 12; skills 13 / 14; jobs list 61 / 91; title+skill filter 391 / 556; job detail 36 / 59; companies search 141 / 224; keyword search 864 / 1347; semantic search 221 / 272; Copilot question 177 / 228; salary estimate 86 / 420.
Load: 4 users 6.1 req/s, p95 2.3 s; 16 users 8.1 req/s, p95 6.1 s; 0 errors in both.

## Known limits
- Keyword (full-text) search is the slowest endpoint (0.3 s warm to over 1 s). A stricter AND-first query would be faster but changes Phase 6 retrieval results, so it was not done.
- The API process holds about 1.4 GB (models, matching pool); plan for 4 GB RAM per API container.
- Throughput under 16 users is low on this laptop; no claim is made about a real server.
- No Redis or extra services were added.
