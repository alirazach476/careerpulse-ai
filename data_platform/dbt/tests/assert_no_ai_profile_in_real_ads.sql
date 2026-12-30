select a.ad_key from {{ ref('int_real_ads') }} a join {{ source('wh', 'fact_job_ads') }} f using (ad_key)
where f.record_type = 'ai_profile'
