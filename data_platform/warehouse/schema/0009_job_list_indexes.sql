-- the job list is ordered by newest posting: indexes in that order let the database stop after one page instead of sorting every matching ad (measured: 416 ms -> see reports/ops/benchmark.json)
CREATE INDEX IF NOT EXISTS fact_job_ads_country_newest_idx ON wh.fact_job_ads (country_key, posted_date DESC NULLS LAST, ad_key DESC) WHERE record_type <> 'ai_profile';
CREATE INDEX IF NOT EXISTS fact_job_ads_newest_idx ON wh.fact_job_ads (posted_date DESC NULLS LAST, ad_key DESC) WHERE record_type <> 'ai_profile';
ANALYZE wh.fact_job_ads;
