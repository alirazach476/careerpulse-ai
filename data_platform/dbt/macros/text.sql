{# Lowercase, drop punctuation except tech-significant chars (+ # . /), collapse whitespace. #}
{% macro normalize_title(col) -%}
  btrim(regexp_replace(regexp_replace(lower({{ col }}), '[^a-z0-9+#./ ]', ' ', 'g'), '\s+', ' ', 'g'))
{%- endmacro %}
