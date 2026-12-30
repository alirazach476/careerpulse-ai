-- Text reading results (Phase 4). Everything here comes from employer-written ad text, never from AI-written text.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS nlp;

CREATE TABLE nlp.skill (
  skill_id smallint PRIMARY KEY, name text NOT NULL UNIQUE, category text NOT NULL, often_boilerplate boolean NOT NULL
);
-- one row per ad whose text was read
CREATE TABLE nlp.ad_text (
  ad_key bigint PRIMARY KEY REFERENCES wh.fact_job_ads(ad_key) ON DELETE CASCADE,
  language text NOT NULL, text_chars integer NOT NULL, sentences integer NOT NULL, standard_share real NOT NULL,
  has_requirements boolean NOT NULL, has_preferred boolean NOT NULL, skills smallint NOT NULL, skills_conf smallint NOT NULL
);
-- one row per skill found in an ad: level, a rough confidence (not a probability) and where it was found (character positions)
CREATE TABLE nlp.ad_skill (
  ad_key bigint NOT NULL REFERENCES wh.fact_job_ads(ad_key) ON DELETE CASCADE,
  skill_id smallint NOT NULL REFERENCES nlp.skill(skill_id),
  level text NOT NULL CHECK (level IN ('required', 'preferred', 'mentioned')),
  confidence real NOT NULL, span_start integer NOT NULL, span_end integer NOT NULL, surface text NOT NULL,
  section text NOT NULL, mentions smallint NOT NULL,
  PRIMARY KEY (ad_key, skill_id)
);
CREATE INDEX ON nlp.ad_skill (skill_id, level);

CREATE TABLE nlp.role (role_key text PRIMARY KEY, role text NOT NULL, ads integer NOT NULL);
CREATE TABLE nlp.title_role (title text PRIMARY KEY, role_key text NOT NULL, seniority text NOT NULL);
CREATE INDEX ON nlp.title_role (role_key);
CREATE TABLE nlp.role_embedding (role_key text PRIMARY KEY, embedding halfvec(384) NOT NULL);
CREATE TABLE nlp.ad_embedding (ad_key bigint PRIMARY KEY REFERENCES wh.fact_job_ads(ad_key) ON DELETE CASCADE, embedding halfvec(384) NOT NULL);

-- repeated ads: group_id = same vacancy (one kept ad); family_id = same post in several places (not merged)
CREATE TABLE nlp.dup (
  ad_key bigint PRIMARY KEY REFERENCES wh.fact_job_ads(ad_key) ON DELETE CASCADE,
  group_id text NOT NULL, family_id text NOT NULL, tier text NOT NULL, max_similarity real NOT NULL,
  group_size integer NOT NULL, family_size integer NOT NULL, is_kept boolean NOT NULL
);
CREATE INDEX ON nlp.dup (group_id);
