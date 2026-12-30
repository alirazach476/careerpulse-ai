SET LOCAL temp_file_limit = '6GB';
SET LOCAL work_mem = '48MB';
SET LOCAL max_parallel_workers_per_gather = 0;
-- Rebuilds the career-path tables from the current ads. Run after new ads are loaded: python -m data_platform.analytics.career_paths
TRUNCATE wh.career_path, wh.career_path_skill, wh.career_path_pair;
CREATE TEMP TABLE _ad ON COMMIT DROP AS
SELECT f.ad_key, tf.job_field AS fld, tf.job_level AS lvl, r.role_key, r.role, c.name AS country, e.display_name AS employer,
       f.salary_min, f.salary_max, f.salary_currency, f.salary_period
FROM wh.fact_job_ads f JOIN wh.title_features tf ON tf.title = f.title JOIN wh.dim_employer e USING (employer_key) LEFT JOIN wh.dim_country c USING (country_key)
LEFT JOIN nlp.dup d ON d.ad_key = f.ad_key LEFT JOIN nlp.title_role tr ON tr.title = f.title LEFT JOIN nlp.role r ON r.role_key = tr.role_key
WHERE f.record_type <> 'ai_profile' AND f.text_origin = 'employer' AND coalesce(d.is_kept, true);
-- one row per (group, ad): fields, and roles with at least 300 ads
CREATE TEMP TABLE _g ON COMMIT DROP AS
SELECT 'field'::text AS kind, fld AS name, fld AS label, ad_key FROM _ad WHERE fld <> 'Not classified'
UNION ALL SELECT 'role', role_key, role, ad_key FROM _ad WHERE role_key IN (SELECT role_key FROM nlp.role WHERE ads >= 300);
CREATE INDEX ON _g (ad_key);
CREATE TEMP TABLE _s ON COMMIT DROP AS SELECT DISTINCT ad_key FROM nlp.ad_skill;
INSERT INTO wh.career_path_skill
SELECT g.kind, g.name, s.skill_id, count(*), count(*) FILTER (WHERE s.level = 'required')
FROM _g g JOIN nlp.ad_skill s USING (ad_key) GROUP BY 1, 2, 3;
CREATE TEMP TABLE _meta ON COMMIT DROP AS
SELECT g.kind, g.name, max(g.label) AS label, count(*) AS ads, count(*) FILTER (WHERE s.ad_key IS NOT NULL) AS ads_with_skills FROM _g g LEFT JOIN _s s USING (ad_key) GROUP BY 1, 2;
CREATE TEMP TABLE _gad ON COMMIT DROP AS
SELECT g.kind, g.name, a.* FROM _g g JOIN _ad a USING (ad_key);
CREATE TEMP TABLE _lv ON COMMIT DROP AS SELECT kind, name, jsonb_object_agg(lvl, n) AS j FROM (SELECT kind, name, lvl, count(*) n FROM _gad GROUP BY 1, 2, 3) q GROUP BY 1, 2;
CREATE TEMP TABLE _co ON COMMIT DROP AS SELECT kind, name, jsonb_object_agg(country, n) AS j FROM (
  SELECT kind, name, country, n, row_number() OVER (PARTITION BY kind, name ORDER BY n DESC) rn FROM (SELECT kind, name, country, count(*) n FROM _gad WHERE country IS NOT NULL GROUP BY 1, 2, 3) x) q WHERE rn <= 8 GROUP BY 1, 2;
CREATE TEMP TABLE _em ON COMMIT DROP AS SELECT kind, name, jsonb_object_agg(employer, n) AS j FROM (
  SELECT kind, name, employer, n, row_number() OVER (PARTITION BY kind, name ORDER BY n DESC) rn FROM (SELECT kind, name, employer, count(*) n FROM _gad GROUP BY 1, 2, 3) x) q WHERE rn <= 8 GROUP BY 1, 2;
CREATE TEMP TABLE _pay ON COMMIT DROP AS SELECT kind, name, jsonb_build_object('currency', cur, 'ads', n, 'q1', q1, 'median', med, 'q3', q3) AS j FROM (
  SELECT *, row_number() OVER (PARTITION BY kind, name ORDER BY n DESC) rn FROM (
    SELECT kind, name, salary_currency AS cur, count(*) n, percentile_cont(0.25) WITHIN GROUP (ORDER BY (salary_min + coalesce(salary_max, salary_min)) / 2) q1,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY (salary_min + coalesce(salary_max, salary_min)) / 2) med, percentile_cont(0.75) WITHIN GROUP (ORDER BY (salary_min + coalesce(salary_max, salary_min)) / 2) q3
    FROM _gad WHERE salary_min > 0 AND salary_period = 'year' AND salary_currency IS NOT NULL GROUP BY 1, 2, 3 HAVING count(*) >= 30) x) q WHERE rn = 1;
INSERT INTO wh.career_path (kind, name, label, ads, ads_with_skills, levels, countries, employers, pay)
SELECT m.kind, m.name, m.label, m.ads, m.ads_with_skills, coalesce(l.j, '{}'), coalesce(c.j, '{}'), coalesce(e.j, '{}'), p.j
FROM _meta m LEFT JOIN _lv l USING (kind, name) LEFT JOIN _co c USING (kind, name) LEFT JOIN _em e USING (kind, name) LEFT JOIN _pay p USING (kind, name);
-- skills named together inside a group: only the 40 most named skills of each group, and only pairs that 20 or more ads share
CREATE TEMP TABLE _top ON COMMIT DROP AS SELECT kind, name, skill_id FROM (SELECT *, row_number() OVER (PARTITION BY kind, name ORDER BY ads DESC) rn FROM wh.career_path_skill) x WHERE rn <= 40;
CREATE TEMP TABLE _as ON COMMIT DROP AS SELECT g.kind, g.name, g.ad_key, s.skill_id FROM _g g JOIN nlp.ad_skill s ON s.ad_key = g.ad_key JOIN _top t ON t.kind = g.kind AND t.name = g.name AND t.skill_id = s.skill_id;
CREATE INDEX ON _as (kind, name, ad_key);
INSERT INTO wh.career_path_pair SELECT a.kind, a.name, a.skill_id, b.skill_id, count(*) FROM _as a JOIN _as b ON b.kind = a.kind AND b.name = a.name AND b.ad_key = a.ad_key AND b.skill_id > a.skill_id
GROUP BY 1, 2, 3, 4 HAVING count(*) >= 20;
ANALYZE wh.career_path; ANALYZE wh.career_path_skill; ANALYZE wh.career_path_pair;
