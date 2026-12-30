"""NFL efficiency and 4th-down decision dashboard.

Reads the Parquet marts exported by run_pipeline.py:
    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).parent / "data"

st.set_page_config(page_title="NFL Efficiency & 4th Downs", page_icon="🏈", layout="wide")


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_parquet(DATA / f"{name}.parquet")


team_season = load("mart_team_season")
team_games = load("fct_team_games")
benchmarks = load("mart_fourth_down_benchmarks")
team_4th = load("mart_team_fourth_down")
teams = load("dim_teams")

seasons = sorted(team_season["season"].unique(), reverse=True)
latest_week = team_games.loc[team_games["season"] == seasons[0], "week"].max()

st.title("NFL Team Efficiency & 4th-Down Decisions")
st.caption(
    f"nflverse play-by-play, {min(seasons)}–{max(seasons)} (through {max(seasons)} week {latest_week}). "
    "EPA = expected points added per play: positive is good for an offense, negative is good for a defense."
)

tab_league, tab_team, tab_4th, tab_method = st.tabs(
    ["League landscape", "Team trends", "4th-down decisions", "Method"]
)

# ---------------------------------------------------------------- league landscape
with tab_league:
    c1, c2 = st.columns([1, 3])
    season = c1.selectbox("Season", seasons, key="league_season")
    neutral = c1.toggle(
        "Neutral situations only",
        value=True,
        help="Win probability 10–90%, outside the last two minutes of each half. "
        "Removes garbage time and end-of-half clock management.",
    )
    off_col = "off_epa_per_play_neutral" if neutral else "off_epa_per_play"
    def_col = "def_epa_per_play_neutral" if neutral else "def_epa_per_play"

    df = team_season[team_season["season"] == season].copy()
    df["record"] = df["wins"].astype(str) + "-" + df["losses"].astype(str) + df["ties"].map(
        lambda t: f"-{t}" if t else ""
    )

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df[off_col],
            y=df[def_col],
            mode="markers+text",
            text=df["team"],
            textposition="top center",
            marker=dict(size=14, color=df["primary_color"], line=dict(width=1.5, color="white")),
            customdata=df[["team_name", "record", "point_differential"]],
            hovertemplate="<b>%{customdata[0]}</b> (%{customdata[1]})<br>"
            "Offense EPA/play: %{x:.3f}<br>Defense EPA/play: %{y:.3f}<br>"
            "Point differential: %{customdata[2]:+}<extra></extra>",
        )
    )
    fig.add_vline(x=df[off_col].mean(), line_dash="dot", line_color="gray")
    fig.add_hline(y=df[def_col].mean(), line_dash="dot", line_color="gray")
    fig.update_yaxes(autorange="reversed", title="Defense EPA/play allowed (better ↑)")
    fig.update_xaxes(title="Offense EPA/play (better →)")
    fig.update_layout(height=620, margin=dict(t=30), showlegend=False)
    c2.plotly_chart(fig, width="stretch")
    c1.markdown(
        "**Top right** = good on both sides of the ball.  \n"
        "Dotted lines mark the league average."
    )

    table = df.sort_values("net_epa_rank")[
        ["net_epa_rank", "team_name", "record", "point_differential",
         "off_epa_per_play", "off_epa_rank", "def_epa_per_play", "def_epa_rank",
         "off_success_rate", "pass_rate_over_expected"]
    ].rename(columns={
        "net_epa_rank": "Rank", "team_name": "Team", "record": "Record",
        "point_differential": "Pt diff", "off_epa_per_play": "Off EPA/play",
        "off_epa_rank": "Off rank", "def_epa_per_play": "Def EPA/play", "def_epa_rank": "Def rank",
        "off_success_rate": "Off success %", "pass_rate_over_expected": "Pass rate over exp. (pp)",
    })
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "Off EPA/play": st.column_config.NumberColumn(format="%.3f"),
            "Def EPA/play": st.column_config.NumberColumn(format="%.3f"),
            "Off success %": st.column_config.NumberColumn(format="percent"),
            "Pass rate over exp. (pp)": st.column_config.NumberColumn(format="%.1f"),
        },
    )

# ---------------------------------------------------------------- team trends
with tab_team:
    c1, c2 = st.columns([1, 3])
    team_names = teams.sort_values("team_name").set_index("team_abbr")["team_name"]
    team = c1.selectbox("Team", team_names.index, format_func=lambda t: team_names[t])
    season_t = c1.selectbox("Season", seasons, key="team_season")
    window = c1.slider("Rolling average (games)", 1, 6, 4)

    row = team_season[(team_season["season"] == season_t) & (team_season["team"] == team)]
    if not row.empty:
        r = row.iloc[0]
        c1.metric("Record", f"{int(r.wins)}-{int(r.losses)}" + (f"-{int(r.ties)}" if r.ties else ""))
        c1.metric("Offense rank (EPA/play)", f"#{int(r.off_epa_rank)}")
        c1.metric("Defense rank (EPA/play)", f"#{int(r.def_epa_rank)}")

    g = team_games[(team_games["team"] == team) & (team_games["season"] == season_t)].sort_values("game_date")
    g = g.assign(
        off_roll=g["off_epa_per_play"].rolling(window, min_periods=1).mean(),
        def_roll=g["def_epa_per_play"].rolling(window, min_periods=1).mean(),
        label=g["week"].astype(str) + " " + g["result"] + " vs " + g["opponent"]
        + " (" + g["points_for"].astype("Int64").astype(str) + "-" + g["points_against"].astype("Int64").astype(str) + ")",
    )
    color = teams.set_index("team_abbr").loc[team, "primary_color"]
    fig = go.Figure()
    fig.add_bar(x=g["week"], y=g["off_epa_per_play"], name="Offense EPA/play (game)",
                marker_color=color, opacity=0.35, hovertext=g["label"])
    fig.add_bar(x=g["week"], y=-g["def_epa_per_play"], name="Defense EPA/play saved (game)",
                marker_color="gray", opacity=0.35, hovertext=g["label"])
    fig.add_scatter(x=g["week"], y=g["off_roll"], name=f"Offense, {window}-game avg",
                    line=dict(color=color, width=3))
    fig.add_scatter(x=g["week"], y=-g["def_roll"], name=f"Defense (sign flipped), {window}-game avg",
                    line=dict(color="black", width=3, dash="dash"))
    fig.add_hline(y=0, line_color="gray")
    fig.update_layout(barmode="group", height=520, xaxis_title="Week",
                      yaxis_title="EPA per play (higher is better for this team)",
                      legend=dict(orientation="h", y=-0.2), margin=dict(t=30))
    c2.plotly_chart(fig, width="stretch")

    hist = team_season[team_season["team"] == team].sort_values("season")
    fig = px.line(hist, x="season", y=["off_epa_per_play", "def_epa_per_play"], markers=True,
                  labels={"value": "EPA/play", "variable": ""}, title="Season by season")
    fig.for_each_trace(lambda t: t.update(name={"off_epa_per_play": "Offense", "def_epa_per_play": "Defense allowed"}[t.name]))
    fig.update_layout(height=320, margin=dict(t=40))
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- 4th downs
with tab_4th:
    st.markdown(
        "**Question:** when teams face 4th down, do they make the choice that has historically produced the most "
        "expected points? The grid below is built from every neutral-situation 4th down in the data."
    )
    view = st.radio("Color the grid by", ["Best decision by EPA", "How often teams actually go for it"],
                    horizontal=True)

    b = benchmarks.copy()
    zone_order = b.sort_values("field_zone_order", ascending=False)["field_zone"].unique().tolist()
    dist_order = b.sort_values("distance_order")["distance_bucket"].unique().tolist()

    if view == "Best decision by EPA":
        code = {"punt": 0, "field_goal": 1, "go": 2}
        b["z"] = b["recommended_decision"].map(code)
        b["txt"] = b["recommended_decision"].fillna("").str.replace("field_goal", "FG").str.upper()
        zmat = b.pivot(index="distance_bucket", columns="field_zone", values="z").reindex(index=dist_order, columns=zone_order)
        tmat = (b.pivot(index="distance_bucket", columns="field_zone", values="txt")
                 .reindex(index=dist_order, columns=zone_order).fillna(""))
        fig = go.Figure(go.Heatmap(
            z=zmat.values, x=zone_order, y=dist_order, text=tmat.values, texttemplate="%{text}",
            colorscale=[[0, "#9aa5b1"], [0.33, "#9aa5b1"], [0.34, "#e3b341"], [0.66, "#e3b341"], [0.67, "#2e8b57"], [1, "#2e8b57"]],
            zmin=0, zmax=2, showscale=False, hoverinfo="skip",
        ))
    else:
        zmat = b.pivot(index="distance_bucket", columns="field_zone", values="go_rate").reindex(index=dist_order, columns=zone_order)
        fig = go.Figure(go.Heatmap(
            z=zmat.values, x=zone_order, y=dist_order, texttemplate="%{z:.0%}",
            colorscale="Greens", zmin=0, zmax=1, colorbar=dict(title="Go rate"),
        ))
    fig.update_layout(height=430, xaxis_title="Field position (own goal line → opponent's end zone)",
                      yaxis_title="Yards to go", margin=dict(t=20))
    # Bucket labels like "1" and "2" would otherwise be read as numbers.
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=zone_order)
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=dist_order, autorange="reversed")
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Green = going for it has produced the most EPA, gold = field goal, gray = punt. Blank cells have too few "
        "attempts to judge. Descriptive, not causal: teams go for it more when the matchup already favors them."
    )

    c1, c2 = st.columns(2)
    trend = team_4th.groupby("season", as_index=False).agg(
        go_rate=("go_attempts", "sum"), downs=("fourth_downs", "sum"),
        go_when_rec=("went_for_it_when_recommended", "sum"), rec=("go_recommended", "sum"),
    )
    trend["Go rate (all 4th downs)"] = trend["go_rate"] / trend["downs"]
    trend["Go rate when the data says go"] = trend["go_when_rec"] / trend["rec"]
    fig = px.line(trend, x="season", y=["Go rate (all 4th downs)", "Go rate when the data says go"],
                  markers=True, title="The league is getting more aggressive")
    fig.update_layout(yaxis_tickformat=".0%", yaxis_title="", legend_title="", height=380,
                      legend=dict(orientation="h", y=-0.25))
    c1.plotly_chart(fig, width="stretch")

    season_4 = c2.selectbox("Season", seasons, key="fourth_season")
    t4 = team_4th[team_4th["season"] == season_4].sort_values("aggressiveness_index")
    fig = px.scatter(
        t4, x="aggressiveness_index", y="epa_left_on_table", text="team",
        hover_data={"team_name": True, "go_attempts": True, "go_recommended": True,
                    "go_conversion_rate": ":.0%", "aggressiveness_index": ":.0%", "epa_left_on_table": ":.1f"},
        title="Who leaves points on the table?",
        labels={"aggressiveness_index": "Went for it when the data said go",
                "epa_left_on_table": "Expected points lost vs. benchmark"},
    )
    fig.update_traces(marker=dict(size=12, color=t4["primary_color"]), textposition="top center")
    fig.update_layout(xaxis_tickformat=".0%", height=380)
    c2.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- method
with tab_method:
    st.markdown(
        """
**Pipeline:** nflverse → Python loader → DuckDB (`raw`) → dbt (`staging` views → `marts` tables, with tests) → Parquet → this app.

**Definitions**
- **EPA (expected points added):** change in the offense's expected points from before to after a play, from nflfastR's model.
- **Scrimmage plays:** passes and runs (including scrambles and sacks), excluding kneels and spikes.
- **Neutral situations:** win probability between 10% and 90%, quarters 1–4, outside the final two minutes of each half.
- **Pass rate over expected:** how much more often a team drops back than nflfastR's model expects, in percentage points.
- **4th-down benchmark:** for each yards-to-go × field-zone cell, the average EPA of going for it, punting and kicking a field
  goal in neutral situations. A choice needs at least 20 attempts to count. The recommendation is the highest-EPA choice.
- **Expected points lost:** for each decision that differed from the benchmark, the benchmark EPA of the recommendation minus
  the benchmark EPA of the choice. Uses cell averages, not the play's actual result, so it measures decisions rather than luck.

**Limitations:** the benchmark is descriptive. Teams self-select into going for it when they expect to convert, which flatters the
go-for-it EPA, and cells are coarse (score, time and team strength aren't modeled).
"""
    )
