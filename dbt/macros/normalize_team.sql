{#- Map relocated franchises to their current abbreviation so every season
    joins to the 32-row teams dimension. -#}
{% macro normalize_team(column) -%}
    case {{ column }}
        when 'OAK' then 'LV'
        when 'SD'  then 'LAC'
        when 'STL' then 'LA'
        else {{ column }}
    end
{%- endmacro %}
