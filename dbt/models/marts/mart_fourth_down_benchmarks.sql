-- League-wide benchmark for each (distance, field zone) cell: what teams chose,
-- and the average EPA each choice produced in neutral game situations.
-- The "recommended" decision is whichever choice produced the most EPA,
-- provided it has at least var('min_fourth_down_sample') attempts.

with base as (
    select * from {{ ref('fct_fourth_downs') }} where is_neutral_situation
),

cells as (
    select
        distance_bucket,
        distance_order,
        field_zone,
        field_zone_order,
        count(*)                                                        as attempts,
        count(*) filter (where decision = 'go')                         as go_attempts,
        count(*) filter (where decision = 'punt')                       as punt_attempts,
        count(*) filter (where decision = 'field_goal')                 as fg_attempts,
        avg(case when decision = 'go' then epa end)                     as avg_epa_go,
        avg(case when decision = 'punt' then epa end)                   as avg_epa_punt,
        avg(case when decision = 'field_goal' then epa end)             as avg_epa_fg,
        avg(case when decision = 'go'
                 then case when is_fourth_down_converted then 1.0 else 0.0 end end) as go_conversion_rate
    from base
    group by 1, 2, 3, 4
),

trusted as (
    select
        *,
        go_attempts::double / attempts                                   as go_rate,
        case when go_attempts   >= {{ var('min_fourth_down_sample') }} then avg_epa_go   end as epa_go_trusted,
        case when punt_attempts >= {{ var('min_fourth_down_sample') }} then avg_epa_punt end as epa_punt_trusted,
        case when fg_attempts   >= {{ var('min_fourth_down_sample') }} then avg_epa_fg   end as epa_fg_trusted
    from cells
)

select
    distance_bucket || ' | ' || field_zone                              as cell_key,
    distance_bucket,
    distance_order,
    field_zone,
    field_zone_order,
    attempts,
    go_attempts,
    punt_attempts,
    fg_attempts,
    go_rate,
    go_conversion_rate,
    avg_epa_go,
    avg_epa_punt,
    avg_epa_fg,
    case
        when coalesce(epa_go_trusted, epa_punt_trusted, epa_fg_trusted) is null then null
        when epa_go_trusted   = greatest(coalesce(epa_go_trusted, -99), coalesce(epa_punt_trusted, -99), coalesce(epa_fg_trusted, -99)) then 'go'
        when epa_fg_trusted   = greatest(coalesce(epa_go_trusted, -99), coalesce(epa_punt_trusted, -99), coalesce(epa_fg_trusted, -99)) then 'field_goal'
        else 'punt'
    end                                                                 as recommended_decision,
    greatest(coalesce(epa_go_trusted, -99), coalesce(epa_punt_trusted, -99), coalesce(epa_fg_trusted, -99)) as recommended_epa,
    epa_go_trusted,
    epa_punt_trusted,
    epa_fg_trusted
from trusted
