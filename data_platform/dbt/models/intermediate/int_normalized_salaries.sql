select s.*,
  s.salary_min * {{ annualization_factor('s.salary_period') }} as annual_min,
  s.salary_max * {{ annualization_factor('s.salary_period') }} as annual_max,
  (coalesce(s.salary_min, s.salary_max) + coalesce(s.salary_max, s.salary_min)) / 2.0
    * {{ annualization_factor('s.salary_period') }} as annual_midpoint
from {{ ref('stg_salaries') }} s
where s.salary_period is not null  {# a salary without a period cannot be annualised; excluded, not guessed #}
