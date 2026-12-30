-- One row per team per game: offensive and defensive efficiency plus the result.

with offense as (
    select
        game_id,
        offense_team                                        as team,
        count(*)                                            as off_plays,
        avg(epa)                                            as off_epa_per_play,
        avg(case when is_success then 1.0 else 0.0 end)     as off_success_rate,
        avg(case when is_dropback then 1.0 else 0.0 end)    as off_dropback_rate,
        avg(case when is_dropback then epa end)             as off_pass_epa_per_play,
        avg(case when not is_dropback then epa end)         as off_rush_epa_per_play,
        avg(case when is_neutral_situation then pass_over_expected end) as off_pass_rate_over_expected
    from {{ ref('fct_plays') }}
    group by 1, 2
),

defense as (
    select
        game_id,
        defense_team                                        as team,
        count(*)                                            as def_plays,
        avg(epa)                                            as def_epa_per_play,
        avg(case when is_success then 1.0 else 0.0 end)     as def_success_rate
    from {{ ref('fct_plays') }}
    group by 1, 2
),

team_games as (
    select game_id, season, week, game_type, is_regular_season, game_date, is_completed,
           home_team as team, away_team as opponent, true as is_home,
           home_score as points_for, away_score as points_against
    from {{ ref('stg_games') }}
    union all
    select game_id, season, week, game_type, is_regular_season, game_date, is_completed,
           away_team as team, home_team as opponent, false as is_home,
           away_score as points_for, home_score as points_against
    from {{ ref('stg_games') }}
)

select
    g.game_id || '_' || g.team                              as team_game_key,
    g.game_id,
    g.season,
    g.week,
    g.game_type,
    g.is_regular_season,
    g.game_date,
    g.team,
    g.opponent,
    g.is_home,
    g.points_for,
    g.points_against,
    g.points_for - g.points_against                         as point_margin,
    case
        when g.points_for > g.points_against then 'W'
        when g.points_for < g.points_against then 'L'
        else 'T'
    end                                                     as result,
    o.off_plays,
    o.off_epa_per_play,
    o.off_success_rate,
    o.off_dropback_rate,
    o.off_pass_epa_per_play,
    o.off_rush_epa_per_play,
    o.off_pass_rate_over_expected,
    d.def_plays,
    d.def_epa_per_play,
    d.def_success_rate,
    o.off_epa_per_play - d.def_epa_per_play                 as net_epa_per_play
from team_games g
join offense o on o.game_id = g.game_id and o.team = g.team
join defense d on d.game_id = g.game_id and d.team = g.team
where g.is_completed
