-- Sanity check on the offense/defense split: in every game, team A's offensive
-- plays should equal team B's defensive plays. Returns games where they don't.
select a.game_id, a.team, a.off_plays, b.def_plays
from {{ ref('fct_team_games') }} a
join {{ ref('fct_team_games') }} b
  on a.game_id = b.game_id and a.opponent = b.team
where a.off_plays <> b.def_plays
