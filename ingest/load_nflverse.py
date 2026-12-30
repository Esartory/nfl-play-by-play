"""Load nflverse play-by-play, schedules and teams into the DuckDB `raw` schema.

Each season is replaced as a unit, so re-running is safe (idempotent):
    python ingest/load_nflverse.py                 # full backfill, 2018 -> current season
    python ingest/load_nflverse.py --current-only  # weekly refresh of the current season
"""
from __future__ import annotations

import argparse
import os
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import nflreadpy as nfl
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.environ.get("NFL_DUCKDB_PATH", ROOT / "data" / "nfl.duckdb"))

# nflverse pbp has ~370 columns; keep only what the models use so the warehouse stays small.
PBP_COLUMNS = [
    "game_id", "play_id", "season", "season_type", "week", "game_date",
    "home_team", "away_team", "posteam", "defteam", "posteam_type",
    "qtr", "down", "ydstogo", "yardline_100", "goal_to_go",
    "game_seconds_remaining", "half_seconds_remaining", "score_differential",
    "play_type", "pass", "rush", "qb_dropback", "qb_scramble", "qb_kneel", "qb_spike",
    "sack", "interception", "fumble_lost", "penalty", "aborted_play",
    "yards_gained", "air_yards", "ep", "epa", "wp", "wpa", "success", "first_down",
    "touchdown", "field_goal_result", "kick_distance",
    "fourth_down_converted", "fourth_down_failed",
    "cpoe", "xpass", "pass_oe", "shotgun", "no_huddle",
    "passer_player_id", "passer_player_name", "rusher_player_id", "rusher_player_name",
    "receiver_player_id", "receiver_player_name",
    "fixed_drive", "fixed_drive_result", "desc",
]


def replace_seasons(con: duckdb.DuckDBPyConnection, table: str, df: pl.DataFrame, seasons: list[int]) -> None:
    """Delete the given seasons from raw.<table> and insert the fresh rows."""
    df = df.with_columns(pl.lit(datetime.now(timezone.utc)).alias("_loaded_at"))
    con.register("incoming", df.to_arrow())
    exists = con.execute(
        "select count(*) from information_schema.tables where table_schema = 'raw' and table_name = ?",
        [table],
    ).fetchone()[0]
    if not exists:
        con.execute(f"create table raw.{table} as select * from incoming")
    else:
        season_list = ",".join(str(s) for s in seasons)
        con.execute(f"delete from raw.{table} where season in ({season_list})")
        con.execute(f"insert into raw.{table} by name select * from incoming")
    con.unregister("incoming")


def main() -> None:
    current = nfl.get_current_season()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", type=int, default=2018, help="first season to load (default 2018)")
    parser.add_argument("--end", type=int, default=current, help=f"last season to load (default {current})")
    parser.add_argument("--current-only", action="store_true", help="reload only the current season")
    args = parser.parse_args()

    seasons = [current] if args.current_only else list(range(args.start, args.end + 1))
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    con.execute("create schema if not exists raw")

    print(f"Loading play-by-play for seasons {seasons[0]}-{seasons[-1]} ...")
    pbp = nfl.load_pbp(seasons)
    pbp = pbp.select([c for c in PBP_COLUMNS if c in pbp.columns])
    replace_seasons(con, "pbp", pbp, seasons)
    print(f"  raw.pbp: {pbp.height:,} rows loaded")

    print("Loading schedules ...")
    schedules = nfl.load_schedules(seasons)
    replace_seasons(con, "schedules", schedules, seasons)
    print(f"  raw.schedules: {schedules.height:,} rows loaded")

    print("Loading teams ...")
    teams = nfl.load_teams()
    con.register("incoming", teams.to_arrow())
    con.execute("create or replace table raw.teams as select * from incoming")
    con.unregister("incoming")
    print(f"  raw.teams: {teams.height} rows loaded")

    con.close()
    print(f"Done -> {DB_PATH}")


if __name__ == "__main__":
    main()
