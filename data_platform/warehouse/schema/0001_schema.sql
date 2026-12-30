-- CareerPulse warehouse schema v1.  Layers: raw (landing, append-only) -> wh (star schema).
-- dbt builds staging/intermediate/marts schemas on top of these.
-- Deferred until data exists (Phase 4): dim_skill, dim_job_role, dim_education, dim_certification,
-- bridge_* tables, fact_skill_demand. dim_location country/city parsing is deferred (location_raw only).
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE SCHEMA raw;
CREATE SCHEMA wh;

-- Deterministic company-name normaliser (also used by dbt). Lowercase, strip punctuation and
-- legal suffixes. Original names are always preserved in dim_company.display_name.
CREATE FUNCTION public.normalize_company(name text) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT NULLIF(btrim(regexp_replace(
    regexp_replace(lower(coalesce(name, '')), '[^a-z0-9 ]', ' ', 'g'),
    '\m(inc|llc|ltd|limited|corp|corporation|gmbh|plc|co|pvt|private)\M', ' ', 'g'), ' '), '')
$$;

------------------------------------------------------------------ RAW (landing)
-- Grain: one row per ingestion run attempt (from state files). Includes failed runs.
CREATE TABLE raw.pipeline_runs (
  source_id text NOT NULL,
  run_id text NOT NULL,
  status text NOT NULL CHECK (status IN ('success','partial','failed')),
  started_at timestamptz NOT NULL,
  fetched int, new_count int, changed_count int, unchanged_count int, quarantined int, requests int,
  parser_version text, partial_errors jsonb, error text,
  loaded_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (source_id, run_id)
);

-- Grain: one row per job version observed in a run (only new/changed versions are stored).
CREATE TABLE raw.job_observations (
  source_id text NOT NULL, external_id text NOT NULL, run_id text NOT NULL,
  source_url text NOT NULL, application_url text,
  title text NOT NULL, company_name text NOT NULL,
  description_text text, description_html text, department text,
  location_raw text, work_mode text CHECK (work_mode IN ('remote','hybrid','onsite')),
  employment_type_raw text, posted_at timestamptz, expires_at timestamptz,
  salary_text text, salary_min numeric, salary_max numeric, salary_currency text,
  salary_period text CHECK (salary_period IN ('hour','day','week','month','year')),
  content_hash text NOT NULL, collected_at timestamptz NOT NULL, parser_version text NOT NULL,
  attribution text,
  PRIMARY KEY (source_id, external_id, run_id),
  FOREIGN KEY (source_id, run_id) REFERENCES raw.pipeline_runs,
  CHECK (salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max),
  CHECK ((salary_min IS NULL AND salary_max IS NULL) OR salary_currency IS NOT NULL)
);
CREATE INDEX ON raw.job_observations (source_id, external_id, collected_at DESC);

-- Grain: one row per job present in a run (incl. unchanged). Drives snapshots and expiry.
CREATE TABLE raw.job_seen (
  source_id text NOT NULL, run_id text NOT NULL, external_id text NOT NULL, content_hash text NOT NULL,
  PRIMARY KEY (source_id, run_id, external_id),
  FOREIGN KEY (source_id, run_id) REFERENCES raw.pipeline_runs
);
CREATE INDEX ON raw.job_seen (source_id, external_id);

------------------------------------------------------------------ WAREHOUSE: dimensions
CREATE TABLE wh.dim_source (
  source_key smallserial PRIMARY KEY, source_id text NOT NULL UNIQUE, name text NOT NULL, url text,
  collection_method text, permission_status text NOT NULL, attribution text,
  redistribution_restrictions text, geographic_coverage text
);
CREATE TABLE wh.dim_company (
  company_key bigserial PRIMARY KEY, normalized_name text NOT NULL UNIQUE, display_name text NOT NULL
);
CREATE TABLE wh.dim_location (
  location_key bigserial PRIMARY KEY, location_raw text NOT NULL UNIQUE
);
CREATE INDEX ON wh.dim_location USING gin (location_raw gin_trgm_ops);
CREATE TABLE wh.dim_work_mode (work_mode_key smallint PRIMARY KEY, code text NOT NULL UNIQUE);
INSERT INTO wh.dim_work_mode VALUES (1,'remote'),(2,'hybrid'),(3,'onsite'),(0,'unknown');
CREATE TABLE wh.dim_employment_type (type_key smallint PRIMARY KEY, code text NOT NULL UNIQUE);
INSERT INTO wh.dim_employment_type VALUES
  (1,'full_time'),(2,'part_time'),(3,'contract'),(4,'internship'),(5,'temporary'),(6,'other'),(0,'unknown');
CREATE TABLE wh.dim_currency (currency_code text PRIMARY KEY CHECK (currency_code ~ '^[A-Z]{3}$'));
CREATE TABLE wh.dim_date (
  date_key int PRIMARY KEY, full_date date NOT NULL UNIQUE, year smallint, quarter smallint,
  month smallint, day smallint, iso_week smallint, day_of_week smallint, is_weekend boolean
);
INSERT INTO wh.dim_date
SELECT to_char(d,'YYYYMMDD')::int, d::date, extract(year from d), extract(quarter from d),
       extract(month from d), extract(day from d), extract(week from d), extract(isodow from d),
       extract(isodow from d) >= 6
FROM generate_series('1990-01-01'::date, '2032-12-31'::date, interval '1 day') d;

------------------------------------------------------------------ WAREHOUSE: facts
-- Grain: one row per (source, external job id) - current state of the posting (SCD type 1;
-- history of observations lives in raw.job_observations and fact_job_daily_snapshots).
CREATE TABLE wh.fact_job_postings (
  job_key bigserial PRIMARY KEY,
  source_key smallint NOT NULL REFERENCES wh.dim_source,
  external_id text NOT NULL,
  company_key bigint NOT NULL REFERENCES wh.dim_company,
  location_key bigint REFERENCES wh.dim_location,
  work_mode_key smallint NOT NULL REFERENCES wh.dim_work_mode,
  employment_type_key smallint NOT NULL REFERENCES wh.dim_employment_type,
  currency_code text REFERENCES wh.dim_currency,
  posted_date_key int REFERENCES wh.dim_date,
  first_seen_date_key int NOT NULL REFERENCES wh.dim_date,
  last_seen_date_key int NOT NULL REFERENCES wh.dim_date,
  first_seen_at timestamptz NOT NULL, last_seen_at timestamptz NOT NULL,
  status text NOT NULL CHECK (status IN ('active','expired')),
  title text NOT NULL, department text, source_url text NOT NULL, application_url text,
  content_hash text NOT NULL, description_text text,
  salary_text text, salary_min numeric, salary_max numeric,
  salary_period text CHECK (salary_period IN ('hour','day','week','month','year')),
  updated_at timestamptz NOT NULL DEFAULT now(),
  search_tsv tsvector GENERATED ALWAYS AS (
    to_tsvector('english', coalesce(title,'') || ' ' || coalesce(description_text,''))) STORED,
  UNIQUE (source_key, external_id),
  CHECK (salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max),
  CHECK (last_seen_at >= first_seen_at)
);
CREATE INDEX ON wh.fact_job_postings USING gin (search_tsv);
CREATE INDEX ON wh.fact_job_postings (company_key);
CREATE INDEX ON wh.fact_job_postings (status, source_key);
CREATE INDEX ON wh.fact_job_postings (posted_date_key);
CREATE INDEX ON wh.fact_job_postings (content_hash);
CREATE INDEX ON wh.fact_job_postings (location_key) WHERE location_key IS NOT NULL;

-- Grain: one row per job per calendar day on which it was present in a run.
CREATE TABLE wh.fact_job_daily_snapshots (
  job_key bigint NOT NULL REFERENCES wh.fact_job_postings ON DELETE CASCADE,
  date_key int NOT NULL REFERENCES wh.dim_date,
  content_hash text NOT NULL,
  PRIMARY KEY (job_key, date_key)
);
CREATE INDEX ON wh.fact_job_daily_snapshots (date_key);

-- Grain: one row per ingestion run attempt.
CREATE TABLE wh.fact_pipeline_runs (
  run_key bigserial PRIMARY KEY,
  source_key smallint NOT NULL REFERENCES wh.dim_source,
  run_id text NOT NULL, date_key int NOT NULL REFERENCES wh.dim_date,
  status text NOT NULL CHECK (status IN ('success','partial','failed')),
  started_at timestamptz NOT NULL,
  fetched int, new_count int, changed_count int, unchanged_count int, quarantined int, requests int,
  error text,
  UNIQUE (source_key, run_id)
);
