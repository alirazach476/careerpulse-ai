{# Every skill row has a level, a confidence between 0 and 1 and a span that ends after it starts. #}
select ad_key, skill_id from {{ source('nlp', 'ad_skill') }}
where level not in ('required', 'preferred', 'mentioned') or confidence < 0 or confidence > 1 or span_end <= span_start
