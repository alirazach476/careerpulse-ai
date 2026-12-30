-- Job field and level read from the title by data_platform.analytics.titles; one row per different title.
CREATE TABLE wh.title_features (
  title text PRIMARY KEY, job_field text NOT NULL, job_level text NOT NULL,
  is_ai_title boolean NOT NULL, says_remote boolean NOT NULL, says_hybrid boolean NOT NULL, rules text NOT NULL
);
