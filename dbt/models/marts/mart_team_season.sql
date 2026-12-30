-- Regular-season team summary: record, overall and neutral-situation efficiency, and league ranks.

with plays as (
    select * from {{ ref('fct_plays') }} where season_type = 'REG'
),

offense as (
    select
        season,
        offense_team                                                        as team,
        count(*)                                                            as off_plays,
        avg(epa)                                                            as off_epa_per_play,
        avg(case when is_neutral_situation then epa end)                    as off_epa_per_play_neutral,
        avg(case when is_success then 1.0 else 0.0 end)                     as off_success_rate,
        avg(case when is_dropback then epa end)                             as off_pass_epa_per_play,
        avg(case when not is_dropback then epa end)                         as off_rush_epa_per_play,
        avg(case when is_neutral_situation then pass_over_expected end)     as pass_rate_over_expected
    from plays
    group by 1, 2
),

defense as (
    select
        season,
        defense_team                                                        as team,
        avg(epa)                                                            as def_epa_per_play,
        avg(case when is_neutral_situation then epa end)                    as def_epa_per_play_neutral,
        avg(case when is_success then 1.0 else 0.0 end)                     as def_success_rate
    from plays
    group by 1, 2
),

records as (
    select
        season,
        team,
        count(*)                                        as games,
        count(*) filter (where result = 'W')            as wins,
        count(*) filter (where result = 'L')            as losses,
        count(*) filter (where result = 'T')            as ties,
        sum(point_margin)                               as point_differential
    from {{ ref('fct_team_games') }}
    where is_regular_season
    group by 1, 2
),

joined as (
    select
        o.season,
        o.team,
        t.team_name,
        t.conference,
        t.division,
        t.primary_color,
        t.secondary_color,
        t.logo_url,
        r.games,
        r.wins,
        r.losses,
        r.ties,
        r.point_differential,
        o.off_plays,
        o.off_epa_per_play,
        o.off_epa_per_play_neutral,
        o.off_success_rate,
        o.off_pass_epa_per_play,
        o.off_rush_epa_per_play,
        o.pass_rate_over_expected,
        d.def_epa_per_play,
        d.def_epa_per_play_neutral,
        d.def_success_rate,
        o.off_epa_per_play - d.def_epa_per_play                     as net_epa_per_play,
        o.off_epa_per_play_neutral - d.def_epa_per_play_neutral     as net_epa_per_play_neutral
    from offense o
    join defense d using (season, team)
    left join records r using (season, team)
    left join {{ ref('dim_teams') }} t on t.team_abbr = o.team
)

select
    season || '_' || team                                                           as team_season_key,
    *,
    rank() over (partition by season order by off_epa_per_play desc)                as off_epa_rank,
    rank() over (partition by season order by def_epa_per_play asc)                 as def_epa_rank,
    rank() over (partition by season order by net_epa_per_play desc)                as net_epa_rank
from joined
