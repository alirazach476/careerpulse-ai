-- Idempotent raw -> wh merge. Safe to re-run; every statement is an upsert or insert-if-missing.

INSERT INTO wh.dim_currency
SELECT DISTINCT upper(salary_currency) FROM raw.job_observations
WHERE salary_currency ~ '^[A-Za-z]{3}$' ON CONFLICT DO NOTHING;

-- One display name per normalised company (the most recent spelling observed).
INSERT INTO wh.dim_company (normalized_name, display_name)
SELECT DISTINCT ON (public.normalize_company(company_name))
       public.normalize_company(company_name), company_name
FROM raw.job_observations
WHERE public.normalize_company(company_name) IS NOT NULL
ORDER BY public.normalize_company(company_name), collected_at DESC
ON CONFLICT (normalized_name) DO NOTHING;

INSERT INTO wh.dim_location (location_raw)
SELECT DISTINCT btrim(location_raw) FROM raw.job_observations
WHERE btrim(coalesce(location_raw, '')) <> '' ON CONFLICT DO NOTHING;

-- Presence window per job from run history (status success/partial only).
CREATE TEMP TABLE _presence ON COMMIT DROP AS
SELECT s.source_id, s.external_id, min(r.started_at) AS first_seen_at, max(r.started_at) AS last_seen_at
FROM raw.job_seen s JOIN raw.pipeline_runs r USING (source_id, run_id)
WHERE r.status IN ('success','partial')
GROUP BY 1, 2;

-- Jobs that are only seen again get new dates; their long texts are not rewritten.
ANALYZE _presence;
UPDATE wh.fact_job_postings f SET first_seen_at = p.first_seen_at, last_seen_at = p.last_seen_at,
  first_seen_date_key = to_char(p.first_seen_at AT TIME ZONE 'UTC', 'YYYYMMDD')::int,
  last_seen_date_key = to_char(p.last_seen_at AT TIME ZONE 'UTC', 'YYYYMMDD')::int, updated_at = now()
FROM _presence p JOIN wh.dim_source ds USING (source_id)
WHERE f.source_key = ds.source_key AND f.external_id = p.external_id
  AND (f.first_seen_at, f.last_seen_at) IS DISTINCT FROM (p.first_seen_at, p.last_seen_at);

-- Latest observed version of the jobs that are new or whose content changed.
CREATE TEMP TABLE _latest_id ON COMMIT DROP AS
SELECT DISTINCT ON (source_id, external_id) source_id, external_id, run_id, content_hash, expires_at
FROM raw.job_observations ORDER BY source_id, external_id, collected_at DESC;
ANALYZE _latest_id;
CREATE TEMP TABLE _latest ON COMMIT DROP AS
SELECT o.* FROM _latest_id i
JOIN wh.dim_source ds USING (source_id)
JOIN raw.job_observations o USING (source_id, external_id, run_id)
LEFT JOIN wh.fact_job_postings f ON f.source_key = ds.source_key AND f.external_id = i.external_id
WHERE f.job_key IS NULL OR f.content_hash IS DISTINCT FROM i.content_hash
   OR f.expires_at IS DISTINCT FROM i.expires_at;
ANALYZE _latest;

INSERT INTO wh.fact_job_postings (
  source_key, external_id, company_key, location_key, work_mode_key, employment_type_key,
  currency_code, posted_date_key, first_seen_date_key, last_seen_date_key, first_seen_at, last_seen_at,
  status, title, department, source_url, application_url, content_hash, description_text,
  salary_text, salary_min, salary_max, salary_period, expires_at)
SELECT ds.source_key, l.external_id, dc.company_key, dl.location_key,
  coalesce(wm.work_mode_key, 0),
  CASE WHEN l.employment_type_raw IS NULL THEN 0
       WHEN l.employment_type_raw ~* 'intern' THEN 4
       WHEN l.employment_type_raw ~* 'part' THEN 2
       WHEN l.employment_type_raw ~* 'contract|freelance' THEN 3
       WHEN l.employment_type_raw ~* 'temp' THEN 5
       WHEN l.employment_type_raw ~* 'full|regular' THEN 1
       ELSE 6 END,
  upper(l.salary_currency),
  (SELECT d.date_key FROM wh.dim_date d WHERE d.full_date = (l.posted_at AT TIME ZONE 'UTC')::date),  -- NULL if outside dim_date range
  to_char(p.first_seen_at AT TIME ZONE 'UTC', 'YYYYMMDD')::int,
  to_char(p.last_seen_at AT TIME ZONE 'UTC', 'YYYYMMDD')::int,
  p.first_seen_at, p.last_seen_at, 'active',
  l.title, l.department, l.source_url, l.application_url, l.content_hash, l.description_text,
  l.salary_text, l.salary_min, l.salary_max, l.salary_period, l.expires_at
FROM _latest l
JOIN _presence p USING (source_id, external_id)
JOIN wh.dim_source ds ON ds.source_id = l.source_id
JOIN wh.dim_company dc ON dc.normalized_name = public.normalize_company(l.company_name)
LEFT JOIN wh.dim_location dl ON dl.location_raw = btrim(l.location_raw)
LEFT JOIN wh.dim_work_mode wm ON wm.code = l.work_mode
ON CONFLICT (source_key, external_id) DO UPDATE SET
  company_key = EXCLUDED.company_key, location_key = EXCLUDED.location_key,
  work_mode_key = EXCLUDED.work_mode_key, employment_type_key = EXCLUDED.employment_type_key,
  currency_code = EXCLUDED.currency_code, posted_date_key = EXCLUDED.posted_date_key,
  first_seen_date_key = EXCLUDED.first_seen_date_key, last_seen_date_key = EXCLUDED.last_seen_date_key,
  first_seen_at = EXCLUDED.first_seen_at, last_seen_at = EXCLUDED.last_seen_at,
  title = EXCLUDED.title, department = EXCLUDED.department, source_url = EXCLUDED.source_url,
  application_url = EXCLUDED.application_url, content_hash = EXCLUDED.content_hash,
  description_text = EXCLUDED.description_text, salary_text = EXCLUDED.salary_text,
  salary_min = EXCLUDED.salary_min, salary_max = EXCLUDED.salary_max,
  salary_period = EXCLUDED.salary_period, expires_at = EXCLUDED.expires_at, updated_at = now()
WHERE wh.fact_job_postings.content_hash IS DISTINCT FROM EXCLUDED.content_hash
   OR wh.fact_job_postings.last_seen_at IS DISTINCT FROM EXCLUDED.last_seen_at
   OR wh.fact_job_postings.first_seen_at IS DISTINCT FROM EXCLUDED.first_seen_at
   OR wh.fact_job_postings.expires_at IS DISTINCT FROM EXCLUDED.expires_at;

-- Presence/expiry. A job is 'expired' only if it is absent from the source's latest COMPLETE
-- (status = success) run. Partial runs never expire anything (a failed board is not a closed job).
UPDATE wh.fact_job_postings f SET status = x.new_status, updated_at = now()
FROM (
  SELECT f2.job_key,
    CASE WHEN lr.started_at IS NULL OR f2.last_seen_at >= lr.started_at THEN 'active' ELSE 'expired' END
      AS new_status
  FROM wh.fact_job_postings f2
  JOIN wh.dim_source ds ON ds.source_key = f2.source_key
  LEFT JOIN LATERAL (
    SELECT max(started_at) AS started_at FROM raw.pipeline_runs r
    WHERE r.source_id = ds.source_id AND r.status = 'success') lr ON true
) x
WHERE f.job_key = x.job_key AND f.status IS DISTINCT FROM x.new_status;

-- Daily snapshots (first run of a day wins; one row per job per day).
INSERT INTO wh.fact_job_daily_snapshots (job_key, date_key, content_hash)
SELECT f.job_key, to_char(r.started_at AT TIME ZONE 'UTC', 'YYYYMMDD')::int, s.content_hash
FROM raw.job_seen s
JOIN raw.pipeline_runs r USING (source_id, run_id)
JOIN wh.dim_source ds ON ds.source_id = s.source_id
JOIN wh.fact_job_postings f ON f.source_key = ds.source_key AND f.external_id = s.external_id
WHERE r.status IN ('success','partial')
ON CONFLICT DO NOTHING;

INSERT INTO wh.fact_pipeline_runs (source_key, run_id, date_key, status, started_at, fetched,
  new_count, changed_count, unchanged_count, quarantined, requests, error)
SELECT ds.source_key, r.run_id, to_char(r.started_at AT TIME ZONE 'UTC', 'YYYYMMDD')::int, r.status,
  r.started_at, r.fetched, r.new_count, r.changed_count, r.unchanged_count, r.quarantined,
  r.requests, r.error
FROM raw.pipeline_runs r JOIN wh.dim_source ds ON ds.source_id = r.source_id
ON CONFLICT (source_key, run_id) DO UPDATE SET status = EXCLUDED.status, error = EXCLUDED.error;
