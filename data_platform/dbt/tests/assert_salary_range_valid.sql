select * from {{ ref('int_normalized_salaries') }}
where annual_min > annual_max or annual_min < 0
