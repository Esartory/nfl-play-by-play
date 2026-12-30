-- Every season in the team-season mart should have exactly 32 teams.
-- Returns the seasons that don't (the test fails if any rows come back).
select season, count(*) as teams
from {{ ref('mart_team_season') }}
group by season
having count(*) <> 32
