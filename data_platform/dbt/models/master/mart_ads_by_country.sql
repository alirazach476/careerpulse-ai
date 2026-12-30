select coalesce(country, 'not stated') as country, count(*) as real_ads,
  count(*) filter (where state = 'open') as open_ads,
  count(*) filter (where state = 'unknown') as not_known_closed_ads,
  count(*) filter (where state = 'closed') as closed_ads,
  count(distinct employer_key) as employers,
  count(*) filter (where salary_min is not null or salary_max is not null) as ads_with_pay,
  min(posted_date) as first_posted, max(posted_date) as last_posted
from {{ ref('int_real_ads') }} where is_canonical
group by 1
