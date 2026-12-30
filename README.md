# NFL Team Efficiency & 4th-Down Decisions

An end-to-end analytics pipeline built on NFL play-by-play data (2018 to the current season). Python loads the raw data,
DuckDB stores it, dbt models and tests it, and a Streamlit dashboard answers two questions:

1. **Which teams are actually good?** Efficiency per play (EPA) on offense and defense, with garbage time removed.
2. **Do coaches make the right call on 4th down?** Each 4th-down decision compared with what has historically
   produced the most expected points in that situation.

<!-- Add a screenshot of the dashboard here: ![dashboard](docs/dashboard.png) -->

## Key findings

- **Efficiency explains winning.** A team's net EPA per play correlates **0.98** with its point differential per game
  across 2018–2026. Offense alone correlates 0.78.
- **The league has gotten much more aggressive on 4th down.** The go-for-it rate on neutral-situation 4th downs nearly
  doubled, from **9% in 2018 to 17.5% in 2025**. In spots where going for it has historically paid off, teams went
  for it **22%** of the time in 2018 and **41%** in 2025.
- **Most teams still leave points on the table.** In 2025 the average team gave up about **11 expected points** over the
  season by kicking when the benchmark said go, or going when it said kick. Carolina was the most aggressive team in
  "go" spots (68%), while Houston gave up the most (≈21 expected points).

## Architecture

```
nflverse (GitHub releases)
   │  ingest/load_nflverse.py   season-level replace, so reloading is safe
   ▼
DuckDB  raw.pbp · raw.schedules · raw.teams
   │  dbt
   ▼
staging (views)   stg_plays · stg_games · stg_teams       rename, type, normalize relocated teams
   ▼
marts (tables)    dim_teams
                  fct_plays (incremental)                 scrimmage plays + neutral-situation flag
                  fct_team_games                          team x game offense/defense EPA + result
                  mart_team_season                        record, EPA, ranks
                  fct_fourth_downs                        every go / punt / FG decision, bucketed
                  mart_fourth_down_benchmarks             best decision per distance x field-zone cell
                  mart_team_fourth_down                   team aggressiveness + expected points lost
   │  run_pipeline.py exports marts to Parquet
   ▼
Streamlit dashboard (app/streamlit_app.py)
```

**Data quality:** 42 dbt tests run on every build: uniqueness and not-null keys, accepted values, relationships to the
team dimension, and two custom checks. One confirms every season has exactly 32 teams. The other confirms that each
team's offensive play count matches its opponent's defensive play count, game by game.

## Running it

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python run_pipeline.py                  # full backfill: ingest -> dbt build -> export (a few minutes)
python run_pipeline.py --current-only   # weekly refresh: reloads only the current season

streamlit run app/streamlit_app.py
```

The dashboard reads only the small Parquet files in `app/data/`, so it can be deployed to Streamlit Community Cloud
without the warehouse. `.github/workflows/refresh.yml` rebuilds those files every Tuesday during the season.

## Definitions and design decisions

| Term | Meaning |
|---|---|
| EPA | Expected points added: the change in the offense's expected points from before to after a play (nflfastR model). |
| Scrimmage plays | Passes and runs, including sacks, scrambles and plays wiped out by penalties. Kneels and spikes are excluded. |
| Neutral situation | Win probability 10–90%, quarters 1–4, outside the final 2 minutes of each half. Thresholds are dbt `vars`. |
| 4th-down benchmark | For each yards-to-go x field-zone cell, the average EPA of go / punt / FG in neutral situations. An option needs at least 20 attempts to count. |
| Expected points lost | For each decision that differed from the benchmark: benchmark EPA of the recommendation minus benchmark EPA of the choice. It uses cell averages rather than the play's result, so it grades the decision, not the luck. |

- **Incremental fact table.** `fct_plays` uses dbt's `delete+insert` strategy, so a weekly refresh rebuilds only the
  latest season.
- **Relocated teams.** Schedules list the Raiders as `OAK` before 2020. A `normalize_team` macro maps old codes to
  current franchises so every season joins to the 32-row dimension.

## Limitations

- The 4th-down benchmark is **descriptive, not causal**. Teams tend to go for it when they expect to convert, which
  flatters the go-for-it EPA. Score, time remaining and team strength aren't modeled. A next step would be a
  win-probability-based model, like the published nflfastR "4th down bot".
- Some benchmark cells, such as long field goals and rare fakes, rest on small samples even above the 20-attempt floor.

## Next steps

- Add player-level marts, such as QB EPA per dropback and CPOE, with a player dimension.
- Replace the bucket benchmark with a logistic conversion model plus win-probability deltas.
- Publish the dashboard and link it here.

Data: [nflverse](https://github.com/nflverse) via [`nflreadpy`](https://github.com/nflverse/nflreadpy).
