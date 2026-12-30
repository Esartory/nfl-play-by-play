-- How each team handles 4th down compared with the league benchmark.
-- "EPA left on the table" = for each decision where the team didn't pick the
-- benchmark's recommendation, the benchmark EPA of the recommendation minus
-- the benchmark EPA of what they chose (benchmark values, not the play's outcome,
-- so luck on the individual play doesn't count).

with decisions as (
    select
        f.*,
        b.recommended_decision,
        b.recommended_epa,
        case f.decision
            when 'go' then b.epa_go_trusted
            when 'punt' then b.epa_punt_trusted
            when 'field_goal' then b.epa_fg_trusted
        end                                                     as chosen_benchmark_epa
    from {{ ref('fct_fourth_downs') }} f
    left join {{ ref('mart_fourth_down_benchmarks') }} b
        on b.distance_bucket = f.distance_bucket
       and b.field_zone = f.field_zone
    where f.is_neutral_situation
      and f.season_type = 'REG'
)

select
    d.season || '_' || d.offense_team                           as team_season_key,
    d.season,
    d.offense_team                                              as team,
    t.team_name,
    t.primary_color,
    count(*)                                                    as fourth_downs,
    count(*) filter (where decision = 'go')                     as go_attempts,
    count(*) filter (where decision = 'go')::double / count(*)  as go_rate,
    avg(case when decision = 'go'
             then case when is_fourth_down_converted then 1.0 else 0.0 end end) as go_conversion_rate,
    count(*) filter (where recommended_decision = 'go')         as go_recommended,
    count(*) filter (where recommended_decision = 'go' and decision = 'go') as went_for_it_when_recommended,
    count(*) filter (where recommended_decision = 'go' and decision = 'go')::double
        / nullif(count(*) filter (where recommended_decision = 'go'), 0)   as aggressiveness_index,
    count(*) filter (where recommended_decision is not null
                       and chosen_benchmark_epa is not null
                       and decision <> recommended_decision)    as decisions_against_benchmark,
    coalesce(sum(case when chosen_benchmark_epa is not null
                      then recommended_epa - chosen_benchmark_epa end), 0) as epa_left_on_table
from decisions d
left join {{ ref('dim_teams') }} t on t.team_abbr = d.offense_team
group by d.season, d.offense_team, t.team_name, t.primary_color
