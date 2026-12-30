{{
    config(
        materialized='incremental',
        unique_key='play_key',
        incremental_strategy='delete+insert'
    )
}}

-- Scrimmage plays (passes and runs, including ones wiped out by penalties) that
-- have an EPA value. This is the standard denominator for efficiency stats.
-- Incremental: a weekly refresh only rebuilds the latest season.

select
    *,
    win_prob between {{ var('neutral_wp_low') }} and {{ var('neutral_wp_high') }}
        and half_seconds_remaining > 120
        and quarter <= 4                                as is_neutral_situation
from {{ ref('stg_plays') }}
where (is_pass or is_rush)
  and play_type not in ('qb_kneel', 'qb_spike')
  and epa is not null
  and offense_team is not null

{% if is_incremental() %}
  and season >= (select max(season) from {{ this }})
{% endif %}
