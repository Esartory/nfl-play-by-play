"""Run the whole pipeline: ingest -> dbt build (models + tests) -> export marts for the app.

    python run_pipeline.py                 # full backfill (2018 -> current season)
    python run_pipeline.py --current-only  # weekly refresh
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "nfl.duckdb"
EXPORT_DIR = ROOT / "app" / "data"
# Small, dashboard-ready tables. Exported to Parquet so the app can be deployed
# (e.g. to Streamlit Community Cloud) without shipping the whole warehouse.
EXPORT_TABLES = [
    "dim_teams",
    "fct_team_games",
    "mart_team_season",
    "mart_fourth_down_benchmarks",
    "mart_team_fourth_down",
]


def run(cmd: list[str]) -> None:
    print(f"\n$ {' '.join(cmd)}")
    subprocess.run(cmd, check=True, cwd=ROOT)


def main() -> None:
    os.environ["NFL_DUCKDB_PATH"] = str(DB_PATH)
    full_refresh = "--current-only" not in sys.argv

    run([sys.executable, "ingest/load_nflverse.py", *sys.argv[1:]])

    # Run dbt as its own process so it releases the DuckDB file before the export step.
    dbt_exe = shutil.which("dbt", path=str(Path(sys.executable).parent)) or shutil.which("dbt")
    if dbt_exe is None:
        sys.exit("dbt not found; install requirements.txt first.")
    dbt_cmd = [dbt_exe, "build", "--project-dir", "dbt", "--profiles-dir", "dbt"]
    if full_refresh:
        dbt_cmd.append("--full-refresh")
    run(dbt_cmd)

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH), read_only=True)
    for table in EXPORT_TABLES:
        out = EXPORT_DIR / f"{table}.parquet"
        con.execute(f"copy marts.{table} to '{out.as_posix()}' (format parquet)")
        print(f"exported marts.{table} -> {out.relative_to(ROOT)}")
    con.close()


if __name__ == "__main__":
    main()
