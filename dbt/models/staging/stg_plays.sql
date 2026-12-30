-- One row per play, renamed and typed. nflverse stores flags as 0/1 doubles,
-- so they are converted to booleans here once.
with source as (
    select * from {{ source('raw', 'pbp') }}
)

select
    game_id || '_' || cast(cast(play_id as integer) as varchar) as play_key,
    game_id,
    cast(play_id as integer)                    as play_id,
    season,
    season_type,
    week,
    cast(game_date as date)                     as game_date,
    {{ normalize_team('posteam') }}             as offense_team,
    {{ normalize_team('defteam') }}             as defense_team,
    {{ normalize_team('home_team') }}           as home_team,
    {{ normalize_team('away_team') }}           as away_team,
    posteam_type = 'home'                       as offense_is_home,

    cast(qtr as integer)                        as quarter,
    cast(down as integer)                       as down,
    cast(ydstogo as integer)                    as yards_to_go,
    cast(yardline_100 as integer)               as yards_from_endzone,
    coalesce(goal_to_go, 0) = 1                 as is_goal_to_go,
    cast(game_seconds_remaining as integer)     as game_seconds_remaining,
    cast(half_seconds_remaining as integer)     as half_seconds_remaining,
    cast(score_differential as integer)         as score_differential,

    play_type,
    coalesce("pass", 0) = 1                     as is_pass,
    coalesce(rush, 0) = 1                       as is_rush,
    coalesce(qb_dropback, 0) = 1                as is_dropback,
    coalesce(qb_scramble, 0) = 1                as is_scramble,
    coalesce(sack, 0) = 1                       as is_sack,
    coalesce(interception, 0) = 1               as is_interception,
    coalesce(fumble_lost, 0) = 1                as is_fumble_lost,
    coalesce(penalty, 0) = 1                    as has_penalty,
    coalesce(shotgun, 0) = 1                    as is_shotgun,
    coalesce(no_huddle, 0) = 1                  as is_no_huddle,
    coalesce(first_down, 0) = 1                 as is_first_down,
    coalesce(touchdown, 0) = 1                  as is_touchdown,
    coalesce(success, 0) = 1                    as is_success,
    coalesce(fourth_down_converted, 0) = 1      as is_fourth_down_converted,

    yards_gained,
    air_yards,
    ep                                          as expected_points,
    epa,
    wp                                          as win_prob,
    wpa,
    cpoe,
    xpass                                       as expected_pass_prob,
    pass_oe                                     as pass_over_expected,
    field_goal_result,
    kick_distance,

    passer_player_id,
    passer_player_name,
    rusher_player_id,
    rusher_player_name,
    receiver_player_id,
    receiver_player_name,

    cast(fixed_drive as integer)                as drive_number,
    fixed_drive_result                          as drive_result,
    "desc"                                      as play_description

from source
-- Rows without a play_type are game/quarter markers and timeouts, not plays.
where play_type is not null
