{# Returns null instead of failing when the denominator is zero or missing. #}
{% macro safe_divide(numerator, denominator) -%}
    case when {{ denominator }} is null or {{ denominator }} = 0 then null
         else ({{ numerator }}) / ({{ denominator }}) end
{%- endmacro %}
