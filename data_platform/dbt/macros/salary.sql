{# Annualisation multipliers. ASSUMPTION (documented in methodology): 2080 work-hours/yr,
   260 work-days/yr, 52 weeks, 12 months. No currency conversion is performed. #}
{% macro annualization_factor(period) -%}
  case {{ period }}
    when 'year' then 1 when 'month' then 12 when 'week' then 52
    when 'day' then 260 when 'hour' then 2080 end
{%- endmacro %}
