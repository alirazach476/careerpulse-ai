# 07. The application (Phase 8)

Run: API `python -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000`, web `npm run build && npm run start` in `apps/frontend` (port 3000; `/api/*` is forwarded to the API so cookies stay same-site). `.env` needs `RESUME_KEY` (a Fernet key) and optionally `APP_ENV=production`.

## Accounts and security
- Passwords: scrypt with a random salt; rules: 10+ characters, not common, not the email. Login errors are generic (no "unknown email" vs "wrong password"). 5 failed logins lock the account for 15 minutes.
- Session: a random token in an HttpOnly cookie (`cp_session`, SameSite=Lax, Secure when `APP_ENV=production`); only its SHA-256 is stored. Changes (POST/PUT/PATCH/DELETE) need the CSRF token (cookie `cp_csrf` plus header `X-CSRF-Token`, compared with the session's value).
- Roles: guest, candidate, researcher, administrator. Pages hide what a role cannot use, and the API enforces it. An administrator cannot demote or disable themselves. First administrator: `python -m apps.backend.app.cli make-admin email` after registering.
- Rate limits per IP (auth 10/min, upload 10/h, assistant 30/min) are counted in Postgres (`app.rate_hit`, fixed windows) and survive restarts; the general limit (240/min) is in process memory.
- API headers: nosniff, frame deny, referrer policy, no-store on JSON. The web app sends a content security policy (same-origin only, no framing, no plugins); it still allows inline scripts and styles because Next.js uses them. Every database call is parameterised; sort and filter names come from fixed lists.
- Audit table `app.audit` (logins, role changes, uploads, deletions, reports). Admin page lists it.
- Email verification and password reset use one-time tokens. Email is sent only when `SMTP_HOST` is set (see `apps/backend/app/mailer.py`); otherwise nothing is sent and, outside production, the token is shown in the response. Tested with a local fake mail server only. Verification is recorded but not enforced.

## Resumes (privacy)
- Upload: PDF, DOCX or UTF-8 text, 2 MB, 12 pages, file type checked by content. Scanned PDFs are read with local OCR (RapidOCR; can misread words). Consent is required; retention 7 to 365 days, then deleted. Up to 5 per account.
- Stored encrypted (Fernet): the text and the extracted profile. Only the owner can read them (other users get 404). Never added to a search index; never sent anywhere.
- The profile is extracted by rules: every value is copied from the text; email and phone are stored only as yes/no. The user edits the skills; analysis and matching use the edited list.
- Delete one resume, or the whole account with everything (`POST /auth/delete-account`); data export as JSON (`GET /auth/export`).

## Resume analysis
Completeness (8-item checklist), keyword coverage against an ad or the skills most named for a field and country, hints (for example "only 1 of 4 bullet lines has a number; state real figures"), a model guess of the job field (macro F1 0.63), a Markdown report. It is not an ATS score and not a hiring probability, and says so.

## Matching
`score = 45 required skills + 25 text similarity + 15 experience + 10 location and work mode + 5 education`, weights adjustable by the user (the page sends the four scored weights). Components that cannot be measured for an ad (no level, no preference) are left out and the rest are re-weighted for that ad; education is never scored. Hard rules first: country, work mode, cities, levels, minimum pay with currency, excluded words, ads the user dismissed or marked not relevant, closed ads. Each result shows its components, matched and missing skills, freshness, source and a link to the original posting. The pool is a random half of the open ads with readable skills in the chosen country (about 40,000 ads at most). Skill coverage is matched / (skills named + 2), so short skill lists do not win by default (measured, `reports/resume/matching_eval_shrink*.json`). Weights are starting heuristics: no hiring or relevance data exists to validate them.

## Endpoints (all under /api/v1)
`auth/*`, `resumes/*` (upload, list, get, profile edit, analyze, report, delete), `jobs` (filters, sort, pages), `jobs/{id}`, `jobs/search` (keyword, semantic, hybrid), `companies`, `companies/{id}`, `me/saved-jobs`, `me/feedback`, `me/applications`, `me/preferences`, `recommendations/jobs`, `career/skill-gap`, `career/roadmap`, `assistant/chat` (server-sent events), `agent/*`, `reports/generate` (researcher and up; md, csv, xlsx, pdf; spreadsheet formula characters neutralised), `admin/*` (administrator), `methodology` (public, numbers read from the evaluation reports), `interviews/prep` and `interviews/check-answer` (templates and rule-based checks, no language model), plus the earlier analytics, prediction and Copilot endpoints.

## Not built
A tried-and-tested real mail provider; OCR for languages other than English; PDF tables beyond 80 rows and non-Latin text; mock interviews and answer grading; Redis (login/upload/assistant limits are in Postgres; the matching pool is cached on disk); learning resources in the roadmap; saved search alerts; company career-page data; MapLibre, shadcn/ui, Plotly, Recharts, TanStack Table (replaced by existing components and ECharts); automated accessibility audit (labels, focus order and contrast were designed in and checked by eye only); load testing.

## Tests
`tests/test_resume.py` (17 unit tests), `tests/integration/test_app.py` (29 API tests: auth flow, lockout, CSRF, roles, resume ownership and deletion, upload validation, SQL-injection strings, reports, SSE, headers). A scripted headless-Edge run covered the main user path (see PROGRESS.md for what it did and did not cover).
