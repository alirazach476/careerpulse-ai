{{ config(severity='warn') }}
{# WARN only: ranges where the top is over 20 times the bottom look like typing errors in the ad. Kept as stated. #}
select ad_key, salary_min, salary_max, salary_currency, salary_period from {{ ref('int_real_ads') }}
where salary_min > 0 and salary_max > salary_min * 20
