{# Real ads by the month they were posted. Datasets cover different years, so a rise can mean a new dataset, not more hiring. #}
select date_trunc('month', posted_date)::date as month, coalesce(country, 'not stated') as country, dataset,
  count(*) as real_ads, count(distinct employer_key) as employers
from {{ ref('int_real_ads') }} where is_canonical and posted_date is not null
group by 1, 2, 3
