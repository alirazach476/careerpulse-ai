{# City = first part of the place written in the ad. Large states and regions are taken out by name, small ones can slip in; ads without a city are left out. #}
select country, city, job_field, state, count(*) as ads from {{ ref('int_ad_features') }} where city is not null group by 1, 2, 3, 4
