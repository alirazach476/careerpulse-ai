# Testing

| Suite | Count | Run | Needs |
|---|---|---|---|
| Unit | 752 | `python -m pytest tests -q --ignore=tests/integration --ignore=tests/e2e` | nothing |
| Integration | 61 | `python -m pytest tests/integration -q` | Postgres container with data |
| Browser E2E + accessibility | 21 | `python -m pytest tests/e2e -q` | API on :8000, web on :3000, Edge |
| Benchmark | - | `python scripts/ops/benchmark.py <url> [seconds]` | running API |

Coverage (apps + data_platform): 65% with unit + integration, 35.5% unit only. Coverage shows what code ran, not that it is correct.

Covered: registration/login/lockout, CSRF, role gating, cross-user isolation, resume upload/encryption/deletion, matching, recommendations, Copilot injection guard, tracker, reports, rate limits across restart, SQL-injection strings in filters, axe-core accessibility (serious/critical fail) in light and dark.

Not covered: load beyond the laptop benchmark, a restore from backup, a real email provider, CI runs on GitHub (never executed, no git repo here). CI runs lint, mypy subset, unit tests, bandit, pip-audit, frontend lint/type-check/build and image builds; it cannot run integration/E2E (no data).
