{# AI-written profiles must never carry a skill marked as stated by an employer. #}
select b.ad_key from {{ source('wh', 'bridge_ad_skill') }} b join {{ source('wh', 'fact_job_ads') }} f using (ad_key)
where f.record_type = 'ai_profile' and b.origin <> 'ai'
