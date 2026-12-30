-- Every 4th-down decision (go, punt or field goal), bucketed by distance and field position.
-- Plays wiped out by penalties (play_type = 'no_play') are excluded because the decision
-- that was actually executed is unclear.

with fourth as (
    select *
    from {{ ref('stg_plays') }}
    where down = 4
      and play_type in ('pass', 'run', 'punt', 'field_goal')
      and offense_team is not null
      and epa is not null
),

bucketed as (
    select
        *,
        case when play_type in ('pass', 'run') then 'go' else play_type end         as decision,

        case
            when yards_to_go = 1 then '1'
            when yards_to_go = 2 then '2'
            when yards_to_go = 3 then '3'
            when yards_to_go <= 5 then '4-5'
            when yards_to_go <= 10 then '6-10'
            else '11+'
        end                                                                         as distance_bucket,
        case
            when yards_to_go = 1 then 1
            when yards_to_go = 2 then 2
            when yards_to_go = 3 then 3
            when yards_to_go <= 5 then 4
            when yards_to_go <= 10 then 5
            else 6
        end                                                                         as distance_order,

        -- 10-yard zones measured from the opponent's end zone: 1 = opp 1-10, 91 = own 1-9
        ((yards_from_endzone - 1) // 10) * 10 + 1                                   as field_zone_start
    from fourth
)

select
    play_key,
    game_id,
    play_id,
    season,
    season_type,
    week,
    offense_team,
    defense_team,
    quarter,
    yards_to_go,
    yards_from_endzone,
    score_differential,
    win_prob,
    decision,
    distance_bucket,
    distance_order,
    field_zone_start                                                                as field_zone_order,
    case
        when field_zone_start <= 41
            then 'Opp ' || field_zone_start || '-' || (field_zone_start + 9)
        else 'Own ' || greatest(100 - (field_zone_start + 9), 1) || '-' || (100 - field_zone_start)
    end                                                                             as field_zone,
    is_fourth_down_converted,
    field_goal_result,
    epa,
    wpa,
    win_prob between {{ var('neutral_wp_low') }} and {{ var('neutral_wp_high') }}
        and half_seconds_remaining > 120
        and quarter <= 4                                                            as is_neutral_situation,
    play_description
from bucketed
