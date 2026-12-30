-- Master job list in the warehouse. Kept apart from wh.fact_job_postings (live API runs) because it has no run history.
-- AI-written profiles are stored with record_type 'ai_profile' so that every count of real jobs can leave them out.
CREATE TABLE raw.master_loads (
  load_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  dataset text NOT NULL, fingerprint text NOT NULL, rows_read int NOT NULL, rows_loaded int NOT NULL, rows_rejected int NOT NULL,
  loaded_at timestamptz NOT NULL DEFAULT now(), seconds numeric
);
CREATE INDEX ON raw.master_loads (dataset, load_id DESC);

-- landing area for one dataset at a time; emptied after each merge
CREATE UNLOGGED TABLE raw.master_landing (
  ad_hash text, record_type text, state text, text_origin text, company text, company_norm text, title text, description text,
  location_raw text, country text, employment_type text, posted_date date, last_seen_date date, status_note text, pay_text text,
  salary_min numeric, salary_max numeric, salary_currency text, salary_period text, job_url text, source text
);
CREATE UNLOGGED TABLE raw.master_landing_skills (ad_hash text, skill text, skill_norm text, origin text);

CREATE TABLE wh.dim_dataset (
  dataset_key smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text NOT NULL UNIQUE, file text NOT NULL,
  is_ai boolean NOT NULL DEFAULT false
);
CREATE TABLE wh.dim_country (country_key smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text NOT NULL UNIQUE);
-- normalised with Unicode letters (dim_company drops Cyrillic, Arabic and Chinese names)
CREATE TABLE wh.dim_employer (
  employer_key int GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name_norm text NOT NULL UNIQUE, display_name text NOT NULL
);
CREATE TABLE wh.dim_skill (
  skill_key int GENERATED ALWAYS AS IDENTITY PRIMARY KEY, skill_norm text NOT NULL UNIQUE, name text NOT NULL
);

-- Grain: one row of the master list (one advertisement, or one AI-written role profile).
CREATE TABLE wh.fact_job_ads (
  ad_key bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  dataset_key smallint NOT NULL REFERENCES wh.dim_dataset,
  ad_hash text NOT NULL,
  employer_key int NOT NULL REFERENCES wh.dim_employer,
  country_key smallint REFERENCES wh.dim_country,
  employment_type_key smallint NOT NULL REFERENCES wh.dim_employment_type (type_key),
  record_type text NOT NULL CHECK (record_type IN ('real','real_closed','ai_profile')),
  state text NOT NULL CHECK (state IN ('open','unknown','closed','not_a_vacancy')),
  text_origin text NOT NULL CHECK (text_origin IN ('employer','ai')),
  title text NOT NULL, location_raw text, posted_date date, last_seen_date date, status_note text,
  pay_text text, salary_min numeric, salary_max numeric, salary_currency text, salary_period text,
  job_url text, source text NOT NULL,
  title_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', title)) STORED,
  UNIQUE (dataset_key, ad_hash),
  CHECK ((record_type = 'ai_profile') = (state = 'not_a_vacancy')),
  CHECK (record_type <> 'ai_profile' OR text_origin = 'ai'),
  CHECK (salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max)
);
CREATE INDEX ON wh.fact_job_ads (employer_key);
CREATE INDEX ON wh.fact_job_ads (country_key, record_type);
CREATE INDEX ON wh.fact_job_ads (posted_date) WHERE record_type <> 'ai_profile';
CREATE INDEX ON wh.fact_job_ads USING gin (title_tsv);

CREATE TABLE wh.job_ad_texts (
  ad_key bigint PRIMARY KEY REFERENCES wh.fact_job_ads ON DELETE CASCADE, description text NOT NULL
);
CREATE TABLE wh.bridge_ad_skill (
  ad_key bigint NOT NULL REFERENCES wh.fact_job_ads ON DELETE CASCADE,
  skill_key int NOT NULL REFERENCES wh.dim_skill,
  origin text NOT NULL CHECK (origin IN ('stated','ai','unknown')),
  PRIMARY KEY (ad_key, skill_key)
);
CREATE INDEX ON wh.bridge_ad_skill (skill_key, origin);
