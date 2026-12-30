select a.*, round(a.jobs_with_salary::numeric / nullif(a.jobs_total, 0), 4) as salary_disclosure_rate
from {{ ref('int_company_hiring_activity') }} a
