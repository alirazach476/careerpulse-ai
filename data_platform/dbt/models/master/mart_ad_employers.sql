select employer_key, max(employer) as employer, count(*) as real_ads,
  count(*) filter (where state <> 'closed') as not_known_closed_ads,
  count(distinct lower(title)) as different_titles, count(distinct country) as countries,
  mode() within group (order by country) as main_country, max(posted_date) as last_posted
from {{ ref('int_real_ads') }} where is_canonical
group by 1
