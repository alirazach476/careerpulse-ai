{# Skills are read only from text the employer wrote. An AI-written profile or AI-written ad text must never reach nlp.* tables. #}
select t.ad_key from {{ source('nlp', 'ad_text') }} t join {{ source('wh', 'fact_job_ads') }} f using (ad_key)
where f.text_origin <> 'employer' or f.record_type = 'ai_profile'
