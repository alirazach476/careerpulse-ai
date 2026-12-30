# Security review (Phase 9, 2026-12-30)

Scope: the application added in Phase 8 (API, web app, resume handling) and the existing ingestion code. Method: a manual review against the specification's section 28 list, automated scans, and tests written for each control. It is a self-review by the developer, not an independent penetration test.

## Automated scans (reports/ops/)
| Tool | Result |
|---|---|
| bandit (`apps`, `data_platform`, `ingestion`) | 0 high-severity findings after fixing 3 (MD5 and SHA-1 used for ids, now marked `usedforsecurity=False`). Remaining medium/low: 18 "SQL built from strings" (B608), 7 `except: pass`, 2 unpinned model downloads, 1 pickle load. Reviewed below. |
| pip-audit | `pip` itself (upgraded to a fixed version). Two open advisories with no fixed release: `lightgbm` (GHSA-fhjh-xqqj-cjf5: a crafted model file can write out of bounds) and `pillow` (GHSA-rr9w-vmjp-9cg9: a crafted TIFF can crash `ImageMath` divide). Neither is reachable: the platform loads only model files it trained itself, and does not call `ImageMath`. Accepted, listed in CI with a comment, to be dropped when fixed releases appear. |
| npm audit | 0 vulnerabilities (info to critical). |

Reviewed bandit items: the 18 B608 findings build SQL with f-strings, but only from fixed fragments (column names, sort orders chosen from a fixed dictionary, `WHERE` pieces assembled by code); every user value goes through query parameters (`%(name)s`). This is covered by tests that send SQL-injection strings to every filter (`test_jobs_filters_pagination_and_injection`). The pickle load reads a cache file this code wrote (`data/cache`), never an upload. The model downloads (`finetune.py`) are an offline experiment script, not part of the running service.

## Controls and their tests
| Spec item | What exists | Test |
|---|---|---|
| Password storage | scrypt, random salt, rules (length, common passwords, not the email) | `test_password_*`, `test_resume.py` |
| Session | random token, only its SHA-256 stored; HttpOnly, SameSite=Lax, Secure when `APP_ENV=production`; 30-day expiry; password reset ends sessions | `test_password_reset_ends_sessions` |
| CSRF | double-submit token on every change | `test_csrf_token_is_required_for_changes` |
| Brute force | 5 failed logins lock an account for 15 minutes; login, upload and assistant limits per address, kept in the database | `test_lockout_*`, `test_login_is_rate_limited`, `test_login_limit_survives_a_restart` |
| User enumeration | the same answer for unknown email, wrong password and existing email at registration | `test_register_login_logout_and_generic_errors` |
| Roles | guest, candidate, researcher, administrator checked in the API; an administrator cannot demote or disable themself; first administrator by command line | `test_roles_and_guests`, `test_admin_cannot_demote_self` |
| Resume privacy | encrypted at rest (Fernet), owner-only (404 for others), consent, retention limit, deletion, never indexed | `test_resume_upload_encryption_ownership_and_deletion`, browser test of cross-user access |
| Upload safety | type from content not name, 2 MB, 12 pages, zip-bomb size check, OCR runs locally | `test_resume_upload_validation`, `test_scanned_pdf_is_read_with_ocr` |
| Prompt injection | the assistant has no language model; retrieved text is screened and never followed as an instruction | `test_injection_screen` in `tests/test_rag.py` and the planted-injection check in `reports/rag/rag_eval.json` (0 obeyed) |
| Output safety | every page renders text as text (React escaping); report cells starting `= + - @` are neutralised | `test_reports_for_researchers_only_and_safe_cells` |
| Headers | API: nosniff, frame deny, referrer policy, no-store on JSON. Web: content security policy (same-origin, no framing, no plugins; inline scripts allowed because Next.js needs them) | `test_security_headers_and_request_id` |
| Secrets | in `.env` / environment only; `/admin/config` shows "set" or "not set"; `.env` not in images (`.dockerignore`) | no test (reviewed by reading the code) |
| Audit | logins, role changes, uploads, deletions and report builds are logged and shown to administrators | |
| Metrics | `/metrics` needs an administrator session or a bearer token | |

## Findings fixed during Phase 9
1. A database-memory limit (256 MB shared memory in the Postgres container) was exhausted by 16 simultaneous keyword searches, returning 503 errors: searches are now limited to 3 at a time and the container's `shm_size` is 512 MB in the compose file (a running container keeps the old value until it is recreated).
2. Resumes saved on Windows (line endings `\r\n`) produced no skills at all: fixed and tested.
3. Dark-mode colour classes followed the operating system, not the site's own toggle: fixed.
4. Accessibility: 4 groups of serious axe-core violations (colour contrast of badges and heat-map cells, names of chart buttons, a scrollable table without keyboard access): fixed; the checks run in the end-to-end tests.

## Not done / open
- No independent penetration test; no formal threat model beyond this table.
- No automated dependency-update bot; no secret scanning in CI beyond the `detect-private-key` pre-commit hook.
- Rate limits are per address: users behind one shared address share a limit; behind a reverse proxy the proxy address must be trusted correctly (`--proxy-headers` is set in the image, the proxy must overwrite `X-Forwarded-For`).
- Cookies are `Secure` only when `APP_ENV=production`: serve the production site over HTTPS only.
- Email delivery is untested against a real provider.
- The web content security policy still allows inline scripts.
