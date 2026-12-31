# Progress tracker
| Phase | Status | Notes |
|---|---|---|
| 0 Planning/feasibility | Done 2026-12-22 | docs/architecture/00_feasibility_and_plan.md |
| 1 Data acquisition MVP | Done (see below) | 5 connectors, registry, bronze/silver/quarantine, 23 tests pass |
| 2 Data engineering | Done 2026-12-27 | Postgres, dbt, Airflow; MinIO and exchange rates not built (not needed so far) |
| 3 Analytics | Done 2026-12-28 | notebooks, statistics, dashboard tables, API, 7-page dashboard |
| 4 NLP | Done 2026-12-28 | skills from text, titles, embeddings, repeated ads, evaluation; docs/architecture/03_nlp.md |
| 5 Machine learning | Done 2026-12-28 | salary, job field, seniority, recommendation baseline; forecast refused; MLflow; docs/architecture/04_ml.md |
| 6 Generative AI (retrieval, tools, Copilot) | Done 2026-12-29 | 53k ads and docs indexed, 5 search modes compared, SQL guard, Copilot, evaluation; no language model; docs/architecture/05_rag.md |
| 7 Agentic AI | Done 2026-12-29 | LangGraph supervisor, task agents, validation agent, 18 typed tools, approval interrupt, 46-task evaluation; no language model; docs/architecture/06_agents.md |
| 8 Full-stack application | Done 2026-12-29 | accounts and roles, resume intelligence, matching, job and company pages, Copilot page, tracker, reports, admin, methodology page; docs/architecture/07_app.md |
| 9 | Done, **not deployed** | tests, monitoring, performance, security review, containers, CI, docs (`docs/ops/`) |
| 10 | Done in part | skill graph, career-transition graph, graph answers without a language model, Bayesian forecast (refused), French skill reading; streaming, learning-to-rank and new markets deliberately not built |

# Decision log
- D1 (2026-12-22): Repo root is the existing folder `CareerVision AI` (not a nested `careerpulse-ai/`). Package dirs follow the spec layout, created only when they hold code.
- D2: Phase 1 storage is local filesystem Parquet/JSONL (same layout as object storage); MinIO deferred to Phase 2 because it adds no value yet.
- D3: Plain-Python async runner now; Airflow wraps the same `run_source` in Phase 2.
- D4: Bronze stores only new/changed records per run; unchanged records only update state (`last_seen`), avoiding reprocessing.
- D5: Remotive category filter empty by default (display-name categories; feed has only ~13 jobs).

# Known issues
- K1: Pakistan coverage is still thin: 64 of ~36.8k jobs mention Pakistan (60 are Himalayas remote roles open to Pakistan, 4 are Greenhouse on-site). No local-portal data (Rozee blocked).
- K2: RESOLVED in warehouse: expiry from raw.job_seen vs latest success run. Only meaningful after >=2 runs per source (currently 1, so nothing has ever expired in real data; logic verified on synthetic data only).
- K3: Robots.txt checking is implemented and unit-tested but unused by approved API sources (APIs are explicit access).
- K4: Salary parsing for free text (Remotive `salary`) deferred to Silver stage (Phase 2); only structured salaries are populated now.
- K5: During Phase 0/1 testing Remotive was called ~5 times in one day, above its ~4/day advice; the `min_hours_between_runs` gate now prevents this.
- K6: Salary marts have `sufficient_sample = false` everywhere: 69 disclosed salaries, from 3 employers (Ashby 61 is one company). Do not present as market salaries.
- K7: Only one real ingestion run per source exists; snapshots/lifecycle/trends are single-day. Needs repeated daily runs.
- K8: Remotive has not been loaded into the warehouse yet (rate-limit gate; run tomorrow).
- K9: dbt 1.13.0-b1 (pre-release) installed; pin a stable version in CI.
- K10: No FX conversion: salaries are per-currency only.
- K11: Lever/Greenhouse data is from 1-2 companies each; company-level conclusions are anecdotal.

# Phase 2 decisions
- D6: dbt owns derived/analytic tables (incl. fact_salary_observations in `marts`); Alembic/merge.sql own the base star schema.
- D7: Run history comes from `_state/*.json` (runs list, capped at 1000); loader skips silver dirs whose run is unknown.
- D8: Each run writes `seen.parquet` (all present jobs) so snapshots/expiry are derivable though bronze/silver store only new/changed versions.
- D9: Exact-dup key includes location (avoid merging distinct vacancies).
- D10: All-requests-failed run is `failed`, not `partial` (found by integration test).

# Volume expansion (2026-12-22)
- Added sources: Himalayas (cursor-paged, ~125k jobs, resumable), Arbeitnow, RemoteOK; 218 verified employer boards (Greenhouse 138, Lever 21, Ashby 59) in configs/boards/ found by scripts/discover_boards.py (probe of ~600 candidate tokens; only boards that exist and list jobs are kept).
- Warehouse after first expansion load: 36,760 jobs, 5,238 companies (was 671 / 25). Himalayas backfill continues via `python -m ingestion.run --source himalayas --until-complete`.
- D11: Paged feeds are resumable (checkpoint cursor in state). A run that does not finish the feed is `partial` and can never expire jobs; Himalayas expiry relies on the source's own expiryDate (stg_jobs treats expires_at < now as expired).
- K12: Lever/Ashby company names are the board token title-cased (payloads carry no company name); Greenhouse/Himalayas use true names. Fix in Phase 4 entity resolution.
- K13: Warehouse load took 3.5 min for 36k jobs; will need COPY-based merge optimisation before ~150k+.
- K14: Field coverage (scripts/field_coverage.sql) is title-keyword approximate; the evaluated classifier is Phase 4. Database-admin roles are scarce (22).
- K15: Arbeitnow feed is Germany-centric; non-commercial use only until agreed with the provider.

# Pakistan expansion (2026-12-23)
- Registry: Mustakbil set to **blocked** (Terms of Use /about/terms forbid automated scraping/crawling/extraction even though robots.txt allows it). Rozee stays blocked. Indeed/Glassdoor not collected (ToS + bot protection); only via authorised partner programmes.
- New connector: SmartRecruiters (list + per-posting detail). Pakistani employers with public SmartRecruiters boards: Devsinc, Cubix Global, e.ocean, Purelogics.
- scripts/discover_boards.py now merges (never loses verified boards), probes 4 workers/host, aborts an ATS after 8 HTTP 429s. Workable and Recruitee rate-limit probing within seconds -> not pursued.
- Probed 2,164 candidate tokens (Pakistani, Gulf, semiconductor, remote-first). Boards now: Greenhouse 152, Lever 25, Ashby 72, SmartRecruiters 13.
- Warehouse 2026-12-23: 91,350 jobs / 15,674 companies; Himalayas backfill ~60k of ~125k (still running).
- Pakistan reality check: ~20 jobs are genuinely located in Pakistan (Devsinc 9, Binance 4, Careem 3, Payoneer, Cubix, Bybit, e.ocean). The other ~475 "Pakistan-listed" jobs are Himalayas remote roles whose eligibility list includes Pakistan; they are NOT Pakistan-based employers.
- K16: Himalayas location_raw is an eligibility list, not a work location. Add a `pakistan_eligible` flag + treat NULL restrictions as "unspecified" in dbt (todo).
- K17: Warehouse load now ~15 min for 55k versions; optimise merge (K13) before full Himalayas load.

# Design-job sources (2026-12-23)
- Reviewed and rejected: Dribbble (ToS forbids automated access), Behance (403 + robots disallow AI crawlers), We Work Remotely (403), Authentic Jobs/Coroflot/Jobspresso (no API / unclear). Working Nomads feed is open but tiny (~39) and terms unread - not added.
- Probed 200 design/creative/games/media employers: boards now Greenhouse 183, Lever 33, Ashby 83, SmartRecruiters 16.
- Warehouse: 109,124 jobs / 17,785 companies. Graphic design (strict title "graphic design"): 188 jobs / 141 employers; broad creative/visual/UX/product-design title match: 1,753 jobs / 951 employers (approximate, title regex).

# Phase 0 source feasibility (2026-12-23, second brief)
- Tool: scripts/feasibility.py + configs/sources/feasibility_candidates.yaml (115 candidates). Reports: reports/source_feasibility/feasibility.{csv,json,md}. Result: 16 verified free official API, 1 licensed dataset, 20 permission required, 33 restricted/prohibited, 6 temporarily unavailable, 39 insufficient information.
- The terms scan is a keyword HEURISTIC; it can false-positive (e.g. Himalayas/Remotive flag "prohibit" for no-onward-redistribution clauses) and false-negative. A human must confirm before any activation. Class 'Verified authorized HTML scraping' is never auto-assigned: nothing is HTML-scraped.
- 28 permission-request drafts in reports/source_feasibility/permission_requests/ (NOT sent; placeholders for sender).
- SkillzDunya: live API now requires a key (1 job/day/key; README says otherwise - live behaviour governs). Monthly open dataset (CC BY 4.0, 1,363 ads, snapshot 2026-12-10) ingested as source `skillzdunya_dataset`: 1,319 loaded, 44 quarantined (no organisation stated). Pakistan-located jobs in warehouse: ~1,065 (was ~20).
- Salary caveat: dataset gives PKR ranges with NO stated period -> kept as disclosed, excluded from annualised salary marts; dbt warn test flags implausible values (e.g. PKR 1 - 9,999,999).
- K18: dataset has no description text and is a single-day snapshot of open ads (not history). Extra fields (education, experience, age limit, BPS, vacancies) live in bronze raw only until Phase 6 extraction.
- Still open from the brief (not started): Teamtailor/Personio/BambooHR/Breezy connectors (need verified company boards), Gulf sites (Bayt/GulfTalent 403, Naukrigulf timeout), USAJobs/Adzuna/Reed/Findwork/Jooble/Careerjet/France Travail (free keys need owner registration), Pakistani company career-page registry, Airflow DAGs, API/dashboard.

# Pakistani company career pages (2026-12-23)
- Tools: scripts/discover_companies.py (verify website, find careers page, detect ATS from the company's own links), scripts/reconcile_boards.py (identity-checked board discovery: accepted only when the ATS API's company name matches). Seed: configs/companies/pk_companies_seed.yaml (112 names; domain hints are hints only). Outputs: configs/companies/pk_registry.yaml, reports/company_registry/pk_companies.{csv,json,md}.
- Results: 79/112 websites verified (33 unreachable = mostly bot protection/timeouts or name mismatch), 66 careers pages found, 57 career pages are HTML-only (NOT scraped: permission required), 9 ATS detected from page HTML (Workable x2, Breezy x2, Workday, JazzHR, Pinpoint, Zoho Recruit, Lever), identity-verified public API boards: Educative (Lever), Devsinc/PureLogics/Mindstorm/Nisum (SmartRecruiters), Motive (Greenhouse), Devsinc + Hugging Face (Workable).
- New connector: Workable widget API (tested on synthetic data; live run BLOCKED by HTTP 429 - this IP was rate-limited by my earlier bulk probing). Retry after cool-down with the 2 listed boards only; do not probe.
- Net warehouse effect small: +18 job versions. Most Pakistani employers either use JS-rendered/own career pages (permission required) or ATS vendors without a public API (Breezy, JazzHR, Pinpoint, Zoho, Workday).
- K19: ATS detection from static HTML misses JavaScript-rendered career widgets (recall unknown); a Playwright pass is possible only for pages whose terms/robots allow it.
- K20: Registry domains are hints; 33 companies unverified. Several (Jazz, Telenor, PTCL, JazzCash, Careem site, Zameen, i2c, Contour, Confiz) did not respond to a plain identified client.

# Workable + Himalayas resume (2026-12-23)
- Workable retry succeeded after cool-down: 39 jobs (Devsinc 34 of which 28 in Pakistan; Hugging Face 5), 2 requests total, no 429. Rule: boards linked from the employer's own page only; never probe Workable.
- Warehouse: 110,500 jobs / 18,587 companies (Himalayas 76,198 of ~125k; backfill had stopped at HTTP 429 + machine/Docker restart). Resumed from saved cursor at 3 s/request, 100 pages/run. A 429 now fails the run (no hammering); resume later or add HIMALAYAS_API_KEY (free key = 60 req/min).
- Docker Desktop had stopped between sessions; restarted Docker Desktop and `docker compose --profile db up -d`. Postgres volume intact (all data present).

# Phase 2 complete: data engineering (2026-12-27)
- **Master list:** 1,593,834 rows (579,170 real not known to be closed, 755,795 real old/closed, 258,869 AI-written). Russia collection stopped at the owner's request.
- **Silver:** 54 datasets to typed Parquet in 3 min 10 s; 1,593,833 kept, 1 rejected (no employer name). Same bytes on Windows and in the Linux container (checked on the UK file).
- **Warehouse:** migration 0003, bulk loader. First full load 31 min; unchanged datasets are skipped (2 s for all 54). Database 8.2 GB.
- **dbt:** 9 new models. Full build of the project: 87 pass, 2 warnings, 0 errors. Warnings: 70 ads with implausibly wide pay ranges, 11 implausible PKR ranges; kept as stated in the ad.
- **Airflow:** both workflows ran from start to finish in the container (weekly twice, daily once with all 11 feeds). Both are paused.
- **Daily merge (K13, K17):** now writes full rows only for new or changed jobs. Nothing new: 171 s -> 19 s. Same result as the old merge, compared by checksum of all jobs and snapshots.
- **Live feeds after the run:** 135,737 jobs (131,632 active, 4,105 expired). They overlap with the master list: never add the two.
- Tests: 639 pass; ruff clean on data_platform, ingestion and tests.
- K21: skills are found by keyword, so "AI", "Recruitment" and "Talent Acquisition" mostly come from standard paragraphs. Flagged with `often_boilerplate`; proper extraction is Phase 4.
- K22: the warehouse has 229,259 employer names, the list count says 190,520, because the two use different name rules. Almost all of the gap is Pakistani schools. For companies with real ads the two agree within 0.4% (96,585 and 96,201).
- K23: a full reload replaces 1.6 million rows and takes about half an hour; normal runs load changed files only.

# Phase 3 complete: analytics (2026-12-28)
- **Exploration and statistics:** two notebooks (35 and 24 cells, run without errors) and 8 questions with tests, sample sizes and limits in `reports/research/findings.json`.
- **Job field and level:** keyword rules over 895,137 different titles. 84% of ads get a field; about 89% right in 150 titles read by hand (one reader, so a rough figure).
- **Tables:** 7 dashboard tables in dbt. All 106 dbt steps: 104 pass, 2 warnings (the two known pay warnings), 0 errors.
- **API:** 11 endpoints, most answers under 0.7 s, slowest 1.5 s before caching.
- **Dashboard:** 7 pages. Checked in a real browser: filters, clicks, table view, search, error message, and a 390 px phone width. No page errors.
- **Airflow:** the weekly workflow now has 5 steps and ran from start to finish in 7.5 minutes with unchanged input files. Both workflows are paused.
- Tests: 671 pass.
- **Correction to Phase 2:** 36,886 real Pakistani ads whose text was written by AI had their AI-written skills marked as stated by the employer. Pakistan's skill numbers from Phase 2 were wrong. Fixed in `clean.py`, tested, and the 3 affected datasets reloaded; 12 rows in South Africa and Russia had the same fault. AI-written skills no longer enter any skill count.
- K24: Phase 3 numbers are not a market census; see `docs/architecture/02_analytics.md`.
- K25: skill names with two spellings are not merged ("MS Office" and "Microsoft Office"). Phase 4.
- K26: no charts for industry, education or years of experience, because no source gives them reliably. Phase 4 can read them from the ad text.
- K27: not built yet: login, rate limiting, landing page, job explorer. Phase 8.

# Phase 4 complete: reading the ad text (2026-12-28)
- **Skills:** 331-skill list read from the text of 824,620 employer-written ads: 7,379,987 skill hits, with level and confidence. On 19 hand-labelled ads not used for tuning: precision 0.61, recall 0.77, F1 0.68, level right in 79%. spaCy phrase matching was tried and scored lower (F1 0.56).
- **Titles:** 895,137 titles to 468,440 roles; 78% good in 60 titles read by hand.
- **Embeddings:** 468,440 roles and 824,620 ads in PostgreSQL (pgvector). Nearest 5 roles share the job field 70% of the time (TF-IDF 66%, random 7%).
- **Repeated ads:** 5,855 ads are repeats in 4,632 groups; 129,621 are in families. On a fresh hand-labelled sample: precision 0.59, recall 1.00, false merges 16%. Nothing is removed from any count.
- **Dashboard:** the Skills page now uses the text reading (skill level filter, required share, ads read). The pairs table no longer lists one pair once per job field.
- Checks: 690 tests pass (17 more with the database), dbt 112 pass and 2 known warnings, 3 notebooks run without errors, browser test of the Skills page without errors.
- **Mistakes found and fixed:** the first repeat rule merged different levels, work types and cities (27% false merges); a first stricter rule still merged ads that differed in shift, language or part/full time (11 wrong merges in a 54-pair sample); skill words like "driving" and "insurance" gave false hits; the pairs list repeated each pair per job field.
- K28: skill precision about 0.6 to 0.7 and the test is small (one reader).
- K29: repeat detection is wrong about 4 in 10 merges on the hard sample; do not use it to delete ads.
- K30: non-English ads (Taiwan, Korea, parts of Europe) have almost no skills read.
- K31: no index for searching by meaning; the dashboard does not use embeddings yet.
- K32: the NLP run is manual (30 minutes for skills, about 2 hours for embeddings on the GPU); it is not in the Airflow workflow, whose image has no torch.
- Not built: LLM or custom NER extractors, model comparison for job classification (Phase 5).

# Phase 5 complete: machine learning (2026-12-28)
- **Salary (US, USD):** 12,020 ads from 788 employers; LightGBM beats the median by field and level (MAE 27,528 against 32,480 USD, R² 0.42) on employers never seen in training; 80% range covers 79.5% after calibration (69% before); withheld for 17% of test ads.
- **Job field and seniority from the description:** macro F1 0.625 and 0.698 (majority class 0.01 and 0.13). Leak test: with level words removed, seniority falls to 0.61. Hand check of 30 disagreements each.
- **Forecast:** refused on purpose. 12 usable months, volume driven by collection growth; the best model equals the naive guess.
- **Recommendation baseline:** same-field precision@10 0.238 against 0.075 random; same-role near zero. A baseline, not a product.
- MLflow tracks all runs; three models registered. Model cards in `docs/model_cards/`.
- K33: pay labels cover 3.5% of US ads, skewed to transparency-law states; estimates are for ads that state pay.
- K34: classifier scores are agreement with title rules, not with truth.
- K35: forecasting needs 24 months of steady collection; not met.
- K36: retraining is manual and not scheduled; drift is reported, not alerted.
- K37: BERTopic, hierarchical clustering and collaborative or learned ranking not built (no data for the last).

## Phase 5 additions (2026-12-29)
- XGBoost and CatBoost added to the pay comparison: tied with LightGBM within noise (MAE 28,215 and 27,565 against 27,528 USD).
- Role clusters (60 k-means clusters, stability 0.58, HDBSCAN unusable) and a records-to-review report (pay outliers, repeat-heavy employers, short ads, volume jumps); no accuracy figure exists for the review list.
- Transformer fine-tune for job field: macro F1 0.40 against 0.625 for the SVM; not used.
- API: pay estimate, field and level guesses, model list, forecast status (refuses), drift report. 4 new API tests.
- Drift report with PSI; country mix of the corpus is at 0.39 (retrain level).

## Phase 6 additions (2026-12-29)
- `rag` schema with 53,391 ads, 1,500 employer profiles, 308 skill profiles, 43 market summaries and project documents (198,006 chunks, pgvector HNSW + full-text).
- Five search modes measured: rerank modes best (documents Hit@10 0.90, MRR 0.77; job search P@5 0.61 to 0.74).
- Copilot with approved SQL tools, SQL guard, abstention, injection screen; API `/api/v1/copilot/ask` and `/search`; 16 unit tests and 3 API tests.
- Evaluation in `reports/rag/rag_eval.json`; numeric 20/20, unanswerable 10/10, injection 0/10 obeyed, document key phrase shown 73%.
- K38: no language model writes text; answers are quotes and templates.
- K39: benchmark is small and was used for bug fixing; only parts are held out (see 05_rag.md).
- K40: ad index is a sample (up to 2,500 per country); the reranker is English-only.
- K41: the HNSW index must be rebuilt after bulk loads (`max_parallel_maintenance_workers=0` is needed inside Docker, which has a small shared memory).
- K42: exact-duplicate rule makes ad counts 2 to 4 lower than a raw row count in some countries (India, France).
- K43: second untuned test (reports/rag/rag_eval_fresh.json): numeric 12/12, documents 69%, all 358 answer numbers found in their own evidence; the phrase screen caught only 1 of 10 paraphrased injections before being widened (8 of 10 after, no longer untouched).

## Phase 7 additions (2026-12-29)
- `data_platform/agents/`: LangGraph graph (supervisor, job search, analytics, resume, recommendation, skill gap, report, knowledge, approval, validation), 18 typed tools with permissions, trace logs.
- API: `POST /api/v1/agent/run` and `POST /api/v1/agent/{run_id}/decision`; 12 unit tests and 3 API tests.
- Evaluation `reports/agents/agent_eval.json`: 46 of 46 tasks (42 of 46 on the first run, then bugs fixed), agent selection 33 of 33, Copilot 12 of 16 on the comparable tasks, validation agent caught all planted faults.
- K44: no language model; interview preparation, career planning prose and market research summaries not built; reports are Markdown only.
- K45: benchmark self-written and tuned on; seeded-fault test is synthetic.
- K46: checkpoints in memory (pending approvals lost on API restart); no application integration exists, so nothing is ever sent.
- K47: first number matcher in the validator was too loose (caught 38% of planted number changes); tightened, now 15 of 15.

## Phase 8 additions (2026-12-29)
- Backend: schema `app` (migration 0007: account, session, one_time_token, outbox, resume, saved_job, feedback, application, preference, audit); routers auth, resumes, jobs and companies, me, career (recommendations, skill gap, roadmap), assistant (SSE), reports, admin, interviews (501), methodology. Full description: `docs/architecture/07_app.md`.
- Frontend: landing page and 19 routes (overview, skills, pay, places, employers, forecasts, jobs, companies, company profile, applications, resume, recommendations, roadmap, Copilot, interviews, research, reports, data quality, methodology, admin, account, login, register, reset).
- Tests: 17 new unit tests (`tests/test_resume.py`), 29 new API tests (`tests/integration/test_app.py`). Totals when written: 749 unit, 56 integration, all passing; ruff clean; `next build` and `tsc` clean.
- Browser check (headless Edge, scripted): register, login, job list and detail, resume upload, recommendations, skill roadmap, Copilot answer, tracker page, admin gate, mobile width: no console errors. Not checked by a script: tracker add/move/delete in the browser (API tests cover it), dark mode of the new pages, admin tabs as an administrator, report download in the browser.
- K48 (superseded by K58): no email was sent. Verification and reset tokens are shown in the response only when APP_ENV is not production; verification is not enforced. Using this for real users needs an email service (a paid or external choice: not made).
- K49 (superseded by K59): rate limits and the matching pool cache lived in one process's memory.
- K50 (superseded by K58): no OCR, no PDF export, interview preparation not built.
- K51: matching weights 45/25/15/10/5 come from the specification and are not validated against hiring outcomes (none exist). Education is not scored because ads carry no reliable education requirement; its weight is spread over the other four.
- K52: the first matching run for a country loads about 40,000 ads and a model (40 to 90 seconds). The API now loads the pool for the countries in PREWARM_COUNTRIES (default United States) in the background at start, so that country is fast once warm. Other countries still take the first-run wait; the proxy timeout is 180 s.
- K53: Copilot streams the agents' steps as they finish, not words, because no text is generated.
- K54: the specification lists shadcn/ui, Plotly, Recharts, TanStack Table and MapLibre. They were not added: existing components, ECharts and a topojson map do the same work.
- K55: the first admin and researcher accounts are made from the command line (`python -m apps.backend.app.cli make-admin email`), by design: nobody can promote themselves.
- K56: bugs found by the browser run, not by the API tests: the resume page crashed because skills are a name-keyed object and not a list; the skill gap page printed "[object Object]" for soft skills; the first recommendation call was cut by the Next proxy at 30 s. All fixed.
- K57 (fix pass): content security policy added on the web app (script and style 'unsafe-inline' remain because Next.js inlines them; a nonce-based policy would be stricter). Bug found by the extra browser run: the tracker, resume list and admin user list did not refresh after a change (cache key mismatch); fixed and rechecked in the browser (add, move, delete; admin tabs; report download 2,309 bytes; dark mode screenshots of 7 pages looked right, checked by eye).
- K58 (second fix pass, 2026-12-30):
  - Email: sent only if SMTP_HOST is set (SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM, SMTP_SECURITY=starttls|ssl|none, APP_BASE_URL). Sending is in a thread; the outbox row says "sent" or "failed: <error type>"; the token is never stored there and is not returned in the response when it was mailed. Tested against a local fake SMTP server, not a real mail provider: a real account (the user's choice, free tiers exist) still has to be configured and tried. Pages added: /verify; /reset reads ?token=.
  - OCR: scanned PDFs are read with RapidOCR (runs locally; pypdfium2 renders pages). On one synthetic scan it read 11 lines but dropped spaces in 3 of them ("3yearsofexperience") and read "Power BI" as "Power Bl"; real scans will differ and were not measured. The page tells users to check the skills. English only.
  - PDF export: reports (first 80 rows per table) and the resume check; Latin characters only (others become ?), and the PDF says so.
  - Interview prep: topics = skills real ads name (share of ads), fixed prompt templates labelled as templates, a rule-based answer check (length, situation/action/result words, a figure, I versus we) that says it is not a grade. No mock interviewer, no question prediction.
  - Not changed: Redis (kept out on purpose), weights validation (no outcome data exists), word-by-word Copilot streaming (needs a language model), shadcn/Plotly/Recharts/TanStack Table/MapLibre, first admin by command line.
  - Operations note: Docker Desktop had stopped (the Postgres container was exited); I started Docker Desktop and the careerpulse-postgres container. Memory pressure on the 16 GB laptop made one test run 6 minutes long.
  - Tests now: 749 unit, 60 integration (4 new API tests plus the replaced interviews test); ruff clean.
- K59 (third fix pass, 2026-12-30):
  - Rate limits for login, upload and the assistant are now counted in Postgres (table `app.rate_hit`, migration 0008), so a restart or a second API process does not reset them (fixed windows: a burst across a window edge can reach twice the limit). The general 240/min limit and request metrics stay in memory on purpose. No Redis: it would add a container on a laptop that already ran out of memory once, and Postgres does this job at this scale.
  - The matching pool is also cached on disk (`data/cache`, 12 hours): a restart loads it in 2.5 s instead of 40 to 90 s.
  - Matching weights: still not validated (no hiring or relevance outcomes exist). What could be measured was measured (`python -m data_platform.resume.evaluate`, reports/resume/matching_eval_shrink*.json, synthetic profiles from real ads, 40 profiles, United States). It found a real defect: skill coverage was matched/named, so an ad naming 3 skills beat ads naming 8. With coverage = matched/(named+2) the source ad reaches the top 20 for 82% of synthetic profiles instead of 0%. Caveat: the check is circular for skills and the source ads had 4 or more named skills, which favours the fix; the shrink of 2 is a judgement, not a tuned optimum (4 scored higher on this same biased check). Real user relevance marks: 0 so far. The methodology page shows this.
  - TanStack Table (v8) now makes every admin and methodology table sortable. Not added, on purpose: MapLibre (needs a map tile server on the internet, so every map view would send requests from the user's browser to a third party and break the same-origin policy; the offline topojson map is kept), Plotly and Recharts (a second and third chart library doing what ECharts already does), shadcn/ui (copies Radix-based components in and restyles the app for no new feature).
  - Still not possible: word-by-word Copilot output needs a language model (see the question in the report).
  - Tests: 751 unit, 61 integration; ruff clean.

## Phase 9 additions (2026-12-30)
- Tests: 752 unit, 61 integration, 21 browser (Playwright on installed Edge, `tests/e2e`). Coverage of `apps` + `data_platform`, unit + integration together: 65% (`reports/ops/coverage_all.json`); unit only 35.5%. Coverage is not proof of correctness.
- Real bugs found by the new tests: CRLF text resumes gave zero skills; an unknown country filter scanned every ad (now answers an empty page at once); stale web server after rebuild; accessibility faults (button labels, scroll regions, heat-map and pill colour contrast) - axe-core is clean in light and dark on 12 pages.
- Performance: two job-list indexes (migration 0009; country filter 416 ms to about 13 ms in a quiet run), skill filter rewritten, pools sized, keyword search limited to 3 at once (16 at once used up the container's shared memory), compose shm 512 MB. Keyword search stays slow (about 0.3 to 1.3 s); see `docs/ops/performance.md`.
- Security: bandit (high) clean after two hash flags; pip-audit leaves two advisories with no fixed version (lightgbm, pillow), judged not reachable; npm audit 0. `/metrics` needs an admin or `METRICS_TOKEN`.
- Containers: `careerpulse-api:local` (3.7 GB) and `careerpulse-web:local` (306 MB) built and smoke-tested (health, jobs, page, web-to-API proxy). Compose profile `app`.
- CI files written (`.github/workflows`, `.pre-commit-config.yaml`) but never run on GitHub: this folder is not a git repository.
- Not done: deployment (needs hosting/domain/cost decision), real email provider, restore test of a backup, legal text. Prettier is configured but not enforced; mypy checks only 9 well-typed files; an earlier `ruff --fix` touched 79 old files under `scripts/`.
- TypeScript is pinned to 6.0.3 because typescript-eslint does not yet support 7.

## Interface redesign (2026-12-30)
- New shell: collapsible sidebar (remembered in the browser), top bar with title search, drawer on small screens; card, skeleton, empty/error states, KPI tiles that set a number beside a real reference (for example a filtered share against the share across all ads).
- New charts (all ECharts, from live API data): treemap, donut, Sankey (field to level to work mode, new `/analytics/flows`), skill network (force graph), pay box plots with 10th to 90th percentile whiskers (`p10`/`p90` added to the pay API), radar and skill table for company comparison, dbt/source donuts and latency bars on the admin dashboard.
- New pages: `/roadmaps` and `/roadmaps/{field|role}/{name}` (21 job fields and 251 roles with enough ads; foundation, core, specialist bands counted from ads; tables `wh.career_path*`, migration 0010, rebuild with `python -m data_platform.analytics.career_paths`, about 2.5 minutes), `/companies/compare`.
- Company logos: not added. No source gives them with a licence and ads carry no company web address; guessing would be invented data. Each employer shows a coloured monogram, labelled as initials.
- Plotly: not added. ECharts draws every chart above, and a second chart library would add about 3.5 MB.
- Mistake found: the first roadmap build query wrote about 43 GB of temporary files, filled the laptop disk, and made Docker's file system read-only. Fixed by restarting Docker Desktop (Postgres removed the files at start) and by capping `temp_file_limit` at 6 GB in the build script. The final build runs in 150 s.
- Not done: violin plots (the API holds no per-ad distribution by group; box plots are drawn instead), a map of cities (no coordinates are stored), forecasts charts (no forecast passes the quality bar; the page says so).

## Phase 10 additions (2026-12-30)
- Built: skill knowledge graph (links, strength, families) and role-to-role career graph, with a page, API, tests and a measured check (`docs/architecture/08_graph.md`, `reports/graph/graph_eval.json`).
- Built later the same day (user asked for all three): (A) graph answers in the Copilot and the agent system, without a language model; (B) a Bayesian skill-demand forecast, tested; (C) French skill reading, tested. Details below.
- Not built, on purpose: Kafka, Spark and streaming ingestion (the data loads in batches and a laptop does not need them), learning-to-rank (no hiring or click outcomes exist to learn from, so any score would be checked only against itself), new markets (need written permission per source).
- Problems met: the first graph build lost its database connection because 370,000 role rows were being inserted when 251 were needed (fixed by keeping only the roles shown); a role-map query that recomputed each role's field was too slow, so the field is stored at build time.

### Phase 10, part A: graph answers without a language model
- New tools `related_skills` and `similar_roles` (`data_platform/rag/tools.py`, agent tools `get_related_skills`, `get_similar_roles`), a Copilot route for each, and a `graph` agent in the agent system. A question such as "What skills go well with Python?" or "Which roles are similar to data analyst?" reads the stored graph and lists links with the counts behind them. Unknown skills or roles get a refusal, not a guess. Every answer says the links are not career moves.
- Measured (`python -m data_platform.rag.evaluate_graph`, `reports/graph/graphrag_eval.json`): 12 skill and 8 role questions all routed with the right skill or role read; 10 other questions stayed on their old routes; all 4 unknown-entity questions were refused by both the Copilot and the agent system; the agent's answer check removed 0 of its claims; none of the 90 questions in the older evaluation sets changed route. The 34 questions were written by the assistant after the rules, and the rules were adjusted when 5 of them failed, so this is a check that the feature works, not an independent score.
- Found on the way: the pay route matched "learn" because it looked for "earn" inside words ("what should I learn alongside SQL" was answered as a pay question). Fixed with word boundaries; no question in the older sets changed.
- Not claimed: that graph expansion improves job search. It was not built, because the existing title-match check could not tell whether widened results are better.

### Phase 10, part B: Bayesian skill-demand forecast
- `python -m data_platform.ml.forecast_bayes` (`reports/ml/forecast_bayes_eval.json`): a local-level model on the logit of each skill's monthly share, exact grid posterior over its two variances (Kalman filter), one version per skill and one with variances shared by the 30 skills. Same 240 one-month-ahead forecasts as the older models.
- Result: still **no forecast is shown**. Its point error is 1.08 times the naive guess (worse), the data rules still fail (12 months, volume grew 19.6 times with collection). What improved is the range: its 80% interval holds 74 to 78% of real values; the naive range holds 52%. The forecasts page and `/api/v1/forecasts/skills` now show this measured result. Model card updated.

### Phase 10, part C: French skill reading
- French chosen because it is the largest non-English group with long text (20,936 French ads from France and Canada; Chinese ads are short, Russian collection was stopped by the owner). `data_platform/nlp/french.py` adds 270 French phrases for 95 taxonomy skills, used only for ads the language check calls French; English reading is untouched (a test checks identical output).
- Measured on samples labelled by the assistant (not a human): over all 20,936 French ads, skills per ad rise from 3.88 to 5.88 and ads with no skill fall from 4,727 to 1,225; recall on 20 ads read in full rises from 9 of 36 named skills to 23 of 36; of 200 skills only the French reader found, 185 were right (92.5%, 95% interval 88 to 95%). Two phrases that failed in the labelled sample were dropped afterwards. Details and errors: `docs/model_cards/french_skill_reader.md`, `reports/nlp/french_skill_eval.json`.
- Applied to the warehouse on 2026-12-31 after the owner approved: 21,230 French ads re-read (`nlp.apply_french`), report tables, career paths and graph rebuilt (graph now 762,167 ads, 252 roles, top-5 same-field 63.4%). Backup tables allow an undo. Caveat: re-running `nlp.run` and `nlp.load` would restore the English-only reading.

