-- APPROXIMATE field coverage by title keywords (a job may match several fields).
-- This is a quick coverage check, NOT the classifier (Phase 4 replaces it with an evaluated model).
with j as (select job_key, lower(title) t from wh.fact_job_postings)
select field, count(*) as jobs from (
  select 'cybersecurity' field, job_key from j where t ~ 'security|cyber|infosec|soc analyst|penetration|appsec|threat|vulnerab|incident response|grc|iam\M'
  union all select 'embedded / firmware / hardware', job_key from j where t ~ 'embedded|firmware|fpga|asic|rtl|verilog|hardware|electrical|electronics|silicon|\mrf\M|pcb|robotics|mechatronic|avionics|rtos|bsp'
  union all select 'data science / ML / AI', job_key from j where t ~ 'data scien|machine learning|\mml\M|\mai\M|deep learning|nlp|computer vision|llm|generative|research scientist|applied scien'
  union all select 'data engineering / analytics / BI', job_key from j where t ~ 'data engineer|analytics|data analyst|business intelligence|\mbi\M|etl|data platform|dbt|warehouse'
  union all select 'software engineering', job_key from j where t ~ 'software|developer|backend|back-end|frontend|front-end|full.?stack|engineer'
  union all select 'devops / cloud / SRE / platform', job_key from j where t ~ 'devops|\msre\M|site reliability|cloud|platform engineer|infrastructure|kubernetes|systems engineer'
  union all select 'QA / test', job_key from j where t ~ '\mqa\M|quality assurance|test engineer|sdet|automation test'
  union all select 'product / project management', job_key from j where t ~ 'product manager|product owner|program manager|project manager|scrum'
  union all select 'design / UX', job_key from j where t ~ 'designer|\mux\M|\mui\M|user experience|product design'
  union all select 'IT support / sysadmin / network', job_key from j where t ~ 'it support|help ?desk|sysadmin|system administrator|network engineer|desktop support|technical support'
  union all select 'database admin', job_key from j where t ~ 'database admin|\mdba\M|database engineer'
  union all select 'sales / marketing / customer', job_key from j where t ~ 'sales|marketing|account executive|customer success|recruit|support specialist'
  union all select 'finance / legal / HR / ops', job_key from j where t ~ 'finance|accountant|legal|counsel|\mhr\M|people partner|operations|payroll|controller'
) x group by 1 order by 2 desc;
