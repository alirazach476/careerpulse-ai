# Monitoring

| Signal | Where | Notes |
|---|---|---|
| Process and database up | `GET /healthz`, `GET /readyz` | for a load balancer or an uptime checker |
| Request counts, error classes, latency histogram per route | `GET /metrics` (Prometheus text) | counters since the process started; route templates, never raw paths, so ids do not create endless label values |
| Last warehouse load age, database up, accounts, stored resumes | `GET /metrics` gauges | `careerpulse_last_load_age_hours` feeds the staleness alert |
| Request log | structured JSON lines with request id, path, status, time | the `X-Request-ID` header is returned to the caller |
| Data quality | admin page, `reports/` and dbt tests | |
| Model drift | admin page "Models" (drift report) | |
| AI quality | admin page "AI monitoring" (retrieval hit rates, agent task results, validation) | no language model: no token cost to watch |
| Audit | admin page "Audit log" | |

Alert rules (`configs/ops/alerts.yml`): more than 2% of requests failing for 10 minutes; p95 above 1 s outside the slow AI routes; database down 2 minutes; no warehouse load for 48 hours; restart. The thresholds come from one laptop benchmark, not production traffic: expect to adjust them.

Prometheus and Grafana are **not** part of the compose file (they would use memory on a laptop). `configs/ops/prometheus.yml` shows how to scrape if you run Prometheus yourself.

Not monitored yet: disk space, container memory, certificate expiry (use the hosting provider's tools), per-user behaviour (deliberately not collected).
