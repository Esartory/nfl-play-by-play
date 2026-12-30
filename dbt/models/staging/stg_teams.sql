select
    team_abbr,
    team_name,
    team_nick,
    team_conf      as conference,
    team_division  as division,
    team_color     as primary_color,
    team_color2    as secondary_color,
    team_logo_espn as logo_url
from {{ source('raw', 'teams') }}
