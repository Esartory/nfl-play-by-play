"""NFL efficiency and 4th-down decision dashboard.

Reads the Parquet marts exported by run_pipeline.py:
    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

DATA = Path(__file__).parent / "data"

# ------------------------------------------------------------------ design tokens
# One palette for the whole app. Offense / "go" is always blue, defense / "field goal"
# always orange, "punt" a neutral gray. Team colors appear only on logos.
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#ececec"
SURFACE = "#ffffff"
BLUE = "#257de0"
ORANGE = "#f47230"
NEUTRAL = "#c9ced6"
SEQ_BLUE = ["#eef5fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
FONT = "Inter, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif"

pio.templates["nfl"] = go.layout.Template(
    layout=dict(
        font=dict(family=FONT, color=TEXT, size=13),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=[BLUE, ORANGE],
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(gridcolor=GRID, zeroline=False, linecolor=GRID, ticks="", title_font=dict(color=TEXT_2, size=12),
                   tickfont=dict(color=TEXT_2)),
        yaxis=dict(gridcolor=GRID, zeroline=False, linecolor=GRID, ticks="", title_font=dict(color=TEXT_2, size=12),
                   tickfont=dict(color=TEXT_2)),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=GRID, font=dict(family=FONT, color=TEXT, size=13)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(color=TEXT_2)),
    )
)
pio.templates.default = "nfl"
PLOT_CONFIG = {"displayModeBar": False}

st.set_page_config(page_title="NFL Efficiency & 4th Downs", page_icon="🏈", layout="wide")
st.markdown(
    """
    <style>
      .block-container {padding-top: 2.2rem; max-width: 1280px;}
      h1 {font-weight: 750; letter-spacing: -0.02em;}
      [data-testid="stMetricValue"] {font-size: 1.7rem; font-weight: 700;}
      [data-testid="stMetricLabel"] p {color: #666666; font-size: 0.85rem;}
      .subtle {color: #666666; font-size: 0.92rem; margin-top: -0.6rem;}
      .chart-title {font-weight: 650; font-size: 1.05rem; margin: 0.2rem 0 0 0;}
      .chart-sub {color: #666666; font-size: 0.88rem; margin: 0 0 0.3rem 0;}
      .team-head {display: flex; align-items: center; gap: 0.9rem; margin-bottom: 0.4rem;}
      .team-head img {width: 64px; height: 64px;}
      .team-head .name {font-size: 1.5rem; font-weight: 700; line-height: 1.1;}
      .team-head .meta {color: #666666; font-size: 0.9rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_parquet(DATA / f"{name}.parquet")


team_season = load("mart_team_season")
team_games = load("fct_team_games")
benchmarks = load("mart_fourth_down_benchmarks")
team_4th = load("mart_team_fourth_down")
teams = load("dim_teams").set_index("team_abbr")

seasons = sorted(team_season["season"].unique(), reverse=True)
latest_week = team_games.loc[team_games["season"] == seasons[0], "week"].max()


def chart_header(title: str, subtitle: str = "") -> None:
    st.markdown(f'<p class="chart-title">{title}</p>' + (f'<p class="chart-sub">{subtitle}</p>' if subtitle else ""),
                unsafe_allow_html=True)


def nick(abbr: str) -> str:
    return teams.loc[abbr, "team_nick"]


def record(r) -> str:
    return f"{int(r.wins)}-{int(r.losses)}" + (f"-{int(r.ties)}" if r.ties else "")


def end_labels(fig: go.Figure, x, items: list[tuple[str, float]], min_gap_px: int = 16) -> None:
    """Direct-label line ends; nudge the two labels apart when the lines finish close together."""
    (n1, y1), (n2, y2) = items
    close = abs(y1 - y2) < 0.03
    hi, lo = ((n1, y1), (n2, y2)) if y1 >= y2 else ((n2, y2), (n1, y1))
    for (name, y), shift in [(hi, min_gap_px // 2 if close else 0), (lo, -min_gap_px // 2 if close else 0)]:
        fig.add_annotation(x=x, y=y, text=f"<b>{name}</b>", showarrow=False, xanchor="left", xshift=10,
                           yshift=shift, font=dict(color=TEXT, size=12))


def add_logos(fig: go.Figure, df: pd.DataFrame, x: str, y: str, size_frac: float = 0.055) -> None:
    """Place each team's logo at its (x, y) point, sized relative to the axis ranges."""
    xr = df[x].max() - df[x].min()
    yr = df[y].max() - df[y].min()
    for _, r in df.iterrows():
        fig.add_layout_image(
            source=r["logo_url"], xref="x", yref="y", x=r[x], y=r[y],
            sizex=xr * size_frac, sizey=yr * size_frac * 1.6,
            xanchor="center", yanchor="middle", layer="above",
        )


# ------------------------------------------------------------------ header
st.title("NFL Team Efficiency & 4th-Down Decisions")
st.markdown(
    f'<p class="subtle">nflverse play-by-play, {min(seasons)}–{max(seasons)} · data through {max(seasons)} week '
    f'{latest_week} · EPA = expected points added per play</p>',
    unsafe_allow_html=True,
)

season = st.selectbox("Season", seasons, key="season", width=160)
ts = team_season[team_season["season"] == season].copy()
ts["logo_url"] = ts["team"].map(teams["logo_url"])
ts["record"] = ts.apply(record, axis=1)
t4 = team_4th[team_4th["season"] == season].copy()
t4["logo_url"] = t4["team"].map(teams["logo_url"])

# Headline tiles
best = ts.sort_values("net_epa_rank").iloc[0]
best_off = ts.sort_values("off_epa_rank").iloc[0]
best_def = ts.sort_values("def_epa_rank").iloc[0]
go_rate = t4["go_attempts"].sum() / t4["fourth_downs"].sum()
prev = team_4th[team_4th["season"] == season - 1]
k1, k2, k3, k4 = st.columns(4)
with k1.container(border=True):
    st.metric("Best team (net EPA/play)", nick(best.team), f"{best.net_epa_per_play:+.3f} · {best.record}",
              delta_color="off", delta_arrow="off")
with k2.container(border=True):
    st.metric("Best offense", nick(best_off.team), f"{best_off.off_epa_per_play:+.3f} EPA/play",
              delta_color="off", delta_arrow="off")
with k3.container(border=True):
    st.metric("Best defense", nick(best_def.team), f"{best_def.def_epa_per_play:+.3f} EPA/play allowed",
              delta_color="off", delta_arrow="off")
with k4.container(border=True):
    delta = None
    if not prev.empty:
        prev_rate = prev["go_attempts"].sum() / prev["fourth_downs"].sum()
        delta = f"{(go_rate - prev_rate) * 100:+.1f} pts vs {season - 1}"
    st.metric("League 4th-down go rate", f"{go_rate:.1%}", delta, delta_color="off")

st.write("")
tab_league, tab_team, tab_4th, tab_method = st.tabs(
    ["League landscape", "Team trends", "4th-down decisions", "Method"]
)

# ------------------------------------------------------------------ league landscape
with tab_league:
    left, right = st.columns([3, 1.15], gap="large")
    with right:
        st.write("")
        neutral = st.toggle(
            "Neutral situations only", value=True,
            help="Win probability 10–90%, outside the last two minutes of each half. "
                 "Removes garbage time and end-of-half clock management.",
        )
        st.markdown(
            "Each logo is a team. **Up and to the right** is good on both sides of the ball. "
            "Dashed lines mark the league average."
        )
    off_col = "off_epa_per_play_neutral" if neutral else "off_epa_per_play"
    def_col = "def_epa_per_play_neutral" if neutral else "def_epa_per_play"

    with left:
        chart_header("Offense vs. defense efficiency",
                     f"{season} regular season · EPA per play" + (" in neutral situations" if neutral else ""))
        fig = go.Figure(go.Scatter(
            x=ts[off_col], y=ts[def_col], mode="markers",
            marker=dict(size=34, opacity=0),  # invisible, larger-than-logo hover targets
            customdata=ts[["team_name", "record", "point_differential", "net_epa_rank"]],
            hovertemplate="<b>%{customdata[0]}</b> · %{customdata[1]}<br>"
                          "Offense: %{x:+.3f} EPA/play<br>Defense: %{y:+.3f} EPA/play allowed<br>"
                          "Point diff: %{customdata[2]:+} · Net rank #%{customdata[3]}<extra></extra>",
        ))
        add_logos(fig, ts, off_col, def_col)
        mx, my = ts[off_col].mean(), ts[def_col].mean()
        fig.add_vline(x=mx, line=dict(color="#b5b5b5", width=1, dash="dash"))
        fig.add_hline(y=my, line=dict(color="#b5b5b5", width=1, dash="dash"))
        pad_x = (ts[off_col].max() - ts[off_col].min()) * 0.08
        pad_y = (ts[def_col].max() - ts[def_col].min()) * 0.10
        x0, x1 = ts[off_col].min() - pad_x, ts[off_col].max() + pad_x
        y0, y1 = ts[def_col].min() - pad_y, ts[def_col].max() + pad_y
        for text, x, y, xa, ya in [
            ("Good offense · good defense", x1, y0, "right", "top"),
            ("Bad offense · good defense", x0, y0, "left", "top"),
            ("Good offense · bad defense", x1, y1, "right", "bottom"),
            ("Bad offense · bad defense", x0, y1, "left", "bottom"),
        ]:
            fig.add_annotation(x=x, y=y, text=text, showarrow=False, xanchor=xa, yanchor=ya,
                               font=dict(color="#9a9a9a", size=12))
        fig.update_xaxes(range=[x0, x1], title="Offense EPA/play  →  better", tickformat="+.2f")
        fig.update_yaxes(range=[y1, y0], title="Defense EPA/play allowed  →  better", tickformat="+.2f")
        fig.update_layout(height=600, showlegend=False)
        st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)

    chart_header("Power rankings", "Ranked by net EPA per play (offense minus defense allowed)")
    table = ts.sort_values("net_epa_rank")[
        ["net_epa_rank", "logo_url", "team_name", "record", "point_differential", "net_epa_per_play",
         "off_epa_per_play", "def_epa_per_play", "off_success_rate",
         "pass_rate_over_expected"]
    ]
    st.dataframe(
        table, hide_index=True, width="stretch", height=420,
        column_config={
            "net_epa_rank": st.column_config.NumberColumn("#", width="small"),
            "logo_url": st.column_config.ImageColumn("", width="small"),
            "team_name": st.column_config.TextColumn("Team", width="medium"),
            "record": "Record",
            "point_differential": st.column_config.NumberColumn("Pt diff", format="%+d"),
            "net_epa_per_play": st.column_config.NumberColumn("Net EPA", format="%+.3f"),
            "off_epa_per_play": st.column_config.NumberColumn("Off EPA", format="%+.3f"),
            "def_epa_per_play": st.column_config.NumberColumn("Def EPA", format="%+.3f"),
            "off_success_rate": st.column_config.ProgressColumn("Off success rate", format="percent",
                                                                min_value=0.35, max_value=0.55),
            "pass_rate_over_expected": st.column_config.NumberColumn("Pass rate over exp.", format="%+.1f pp"),
        },
    )

# ------------------------------------------------------------------ team trends
with tab_team:
    c1, c2 = st.columns([1, 3], gap="large")
    names = teams["team_name"].sort_values()
    with c1:
        team = st.selectbox("Team", names.index, format_func=lambda t: names[t],
                            index=list(names.index).index(best.team))
        window = st.slider("Rolling average (games)", 1, 6, 4)
    row = ts[ts["team"] == team]
    with c2:
        if not row.empty:
            r = row.iloc[0]
            st.markdown(
                f'<div class="team-head"><img src="{teams.loc[team, "logo_url"]}">'
                f'<div><div class="name">{r.team_name}</div>'
                f'<div class="meta">{season} · {r.record} · {r.division}</div></div></div>',
                unsafe_allow_html=True,
            )
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Net EPA rank", f"#{int(r.net_epa_rank)}")
            m2.metric("Offense rank", f"#{int(r.off_epa_rank)}")
            m3.metric("Defense rank", f"#{int(r.def_epa_rank)}")
            m4.metric("Point differential", f"{int(r.point_differential):+d}")

    g = team_games[(team_games["team"] == team) & (team_games["season"] == season)].sort_values("game_date")
    g = g.assign(
        off_roll=g["off_epa_per_play"].rolling(window, min_periods=1).mean(),
        def_roll=(-g["def_epa_per_play"]).rolling(window, min_periods=1).mean(),
        label=g["result"] + " " + g["points_for"].astype("Int64").astype(str) + "–"
        + g["points_against"].astype("Int64").astype(str) + " vs " + g["opponent"],
    )
    chart_header("Game-by-game efficiency",
                 f"Dots are single games; lines are the {window}-game rolling average. "
                 "Defense is sign-flipped so higher is better for both.")
    fig = go.Figure()
    for col_game, col_roll, name, color in [
        ("off_epa_per_play", "off_roll", "Offense", BLUE),
        ("def_epa_per_play", "def_roll", "Defense", ORANGE),
    ]:
        y_game = g[col_game] if col_game.startswith("off") else -g[col_game]
        fig.add_scatter(x=g["week"], y=y_game, mode="markers", name=f"{name} (game)", showlegend=False,
                        marker=dict(size=9, color=color, opacity=0.35, line=dict(color=SURFACE, width=2)),
                        customdata=g[["label"]],
                        hovertemplate=f"Week %{{x}} · %{{customdata[0]}}<br>{name}: %{{y:+.3f}}<extra></extra>")
        fig.add_scatter(x=g["week"], y=g[col_roll], mode="lines", name=name,
                        line=dict(color=color, width=2.5, shape="spline", smoothing=0.4), hoverinfo="skip")
    if not g.empty:
        end_labels(fig, g["week"].iloc[-1],
                   [("Offense", g["off_roll"].iloc[-1]), ("Defense", g["def_roll"].iloc[-1])])
    fig.add_hline(y=0, line=dict(color="#b5b5b5", width=1))
    fig.update_xaxes(title="Week", dtick=2, range=[0.5, g["week"].max() + 0.5] if not g.empty else None)
    fig.update_yaxes(title="EPA per play (higher = better)", tickformat="+.2f")
    fig.update_layout(height=430, showlegend=False, margin=dict(r=80), hovermode="closest")
    st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)

    hist = team_season[team_season["team"] == team].sort_values("season")
    chart_header("Season by season", "Regular-season EPA per play; defense sign-flipped so higher is better")
    fig = go.Figure()
    for y, name, color in [(hist["off_epa_per_play"], "Offense", BLUE), (-hist["def_epa_per_play"], "Defense", ORANGE)]:
        fig.add_scatter(x=hist["season"], y=y, mode="lines+markers", name=name,
                        line=dict(color=color, width=2.5),
                        marker=dict(size=9, color=color, line=dict(color=SURFACE, width=2)),
                        hovertemplate=f"%{{x}} · {name}: %{{y:+.3f}}<extra></extra>")
    end_labels(fig, hist["season"].iloc[-1],
               [("Offense", hist["off_epa_per_play"].iloc[-1]), ("Defense", -hist["def_epa_per_play"].iloc[-1])])
    fig.add_hline(y=0, line=dict(color="#b5b5b5", width=1))
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(tickformat="+.2f")
    fig.update_layout(height=300, showlegend=False, margin=dict(r=80))
    st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)

# ------------------------------------------------------------------ 4th downs
with tab_4th:
    st.markdown(
        "**Do coaches make the right call on 4th down?** The grid shows which choice has historically produced "
        "the most expected points in each situation, built from every neutral-situation 4th down since "
        f"{min(seasons)}."
    )
    view = st.segmented_control("Show", ["Best decision", "How often teams go for it"], default="Best decision")

    b = benchmarks.copy()
    zone_order = b.sort_values("field_zone_order", ascending=False)["field_zone"].unique().tolist()
    dist_order = b.sort_values("distance_order")["distance_bucket"].unique().tolist()
    piv = lambda col: b.pivot(index="distance_bucket", columns="field_zone", values=col).reindex(  # noqa: E731
        index=dist_order, columns=zone_order)
    hover = (piv("attempts").fillna(0).astype(int).astype(str) + " plays · went for it "
             + (piv("go_rate") * 100).round(0).fillna(0).astype(int).astype(str) + "% · converted "
             + (piv("go_conversion_rate") * 100).round(0).astype("Int64").astype(str).replace("<NA>", "–") + "%")

    if view == "How often teams go for it":
        chart_header("How often teams actually go for it", "Share of 4th downs where the offense went for it")
        z = piv("go_rate")
        fig = go.Figure(go.Heatmap(
            z=z.values, x=zone_order, y=dist_order, xgap=2, ygap=2,
            text=hover.values, texttemplate="%{z:.0%}", hovertemplate="%{y} to go · %{x}<br>%{text}<extra></extra>",
            colorscale=[[i / (len(SEQ_BLUE) - 1), c] for i, c in enumerate(SEQ_BLUE)], zmin=0, zmax=1,
            colorbar=dict(title="", tickformat=".0%", thickness=10, outlinewidth=0),
        ))
    else:
        chart_header("Best decision by expected points",
                     "Blue = go for it · orange = field goal · gray = punt · blank = too few plays to judge")
        code = {"punt": 0, "field_goal": 1, "go": 2}
        z = piv("recommended_decision").replace(code)
        labels = piv("recommended_decision").replace({"go": "GO", "field_goal": "FG", "punt": "PUNT"}).fillna("")
        fig = go.Figure(go.Heatmap(
            z=z.values.astype(float), x=zone_order, y=dist_order, xgap=2, ygap=2,
            customdata=hover.values, text=labels.values, texttemplate="<b>%{text}</b>",
            textfont=dict(color=SURFACE, size=12),
            hovertemplate="%{y} to go · %{x}<br>Best: %{text}<br>%{customdata}<extra></extra>",
            colorscale=[[0, NEUTRAL], [0.33, NEUTRAL], [0.34, ORANGE], [0.66, ORANGE], [0.67, BLUE], [1, BLUE]],
            zmin=0, zmax=2, showscale=False,
        ))
    fig.update_xaxes(type="category", categoryarray=zone_order, title="Field position  →  toward opponent's end zone",
                     showgrid=False)
    fig.update_yaxes(type="category", categoryarray=dist_order, autorange="reversed", title="Yards to go",
                     showgrid=False)
    fig.update_layout(height=400)
    st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)
    st.caption("Descriptive, not causal: teams go for it more when the matchup already favors them, "
               "which flatters the go-for-it numbers.")

    c1, c2 = st.columns(2, gap="large")
    with c1:
        trend = team_4th.groupby("season", as_index=False)[
            ["go_attempts", "fourth_downs", "went_for_it_when_recommended", "go_recommended"]].sum()
        trend["all"] = trend["go_attempts"] / trend["fourth_downs"]
        trend["rec"] = trend["went_for_it_when_recommended"] / trend["go_recommended"]
        chart_header("The league keeps getting more aggressive", "Go-for-it rate by season")
        fig = go.Figure()
        for col, name, color in [("rec", "When the data says go", BLUE), ("all", "All 4th downs", ORANGE)]:
            fig.add_scatter(x=trend["season"], y=trend[col], mode="lines+markers", name=name,
                            line=dict(color=color, width=2.5),
                            marker=dict(size=9, color=color, line=dict(color=SURFACE, width=2)),
                            hovertemplate=f"%{{x}} · {name}: %{{y:.1%}}<extra></extra>")
            fig.add_annotation(x=trend["season"].iloc[-1], y=trend[col].iloc[-1], text=f"<b>{name}</b>",
                               showarrow=False, xanchor="right", yanchor="bottom", yshift=10,
                               font=dict(color=TEXT, size=12))
        fig.update_yaxes(tickformat=".0%", rangemode="tozero")
        fig.update_xaxes(dtick=1)
        fig.update_layout(height=380, showlegend=False)
        st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)
    with c2:
        chart_header(f"Who leaves points on the table? ({season})",
                     "Further right = goes for it more when the data says go · higher = fewer expected points lost")
        d = t4.dropna(subset=["aggressiveness_index"])
        fig = go.Figure(go.Scatter(
            x=d["aggressiveness_index"], y=d["epa_left_on_table"], mode="markers",
            marker=dict(size=30, opacity=0),
            customdata=d[["team_name", "go_attempts", "go_recommended", "go_conversion_rate"]],
            hovertemplate="<b>%{customdata[0]}</b><br>Went for it in %{x:.0%} of go spots "
                          "(%{customdata[2]} spots)<br>Go attempts: %{customdata[1]} · converted "
                          "%{customdata[3]:.0%}<br>Expected points lost: %{y:.1f}<extra></extra>",
        ))
        add_logos(fig, d, "aggressiveness_index", "epa_left_on_table", size_frac=0.07)
        fig.add_vline(x=d["aggressiveness_index"].mean(), line=dict(color="#b5b5b5", width=1, dash="dash"))
        fig.add_hline(y=d["epa_left_on_table"].mean(), line=dict(color="#b5b5b5", width=1, dash="dash"))
        fig.update_xaxes(tickformat=".0%", title="Went for it when the data said go")
        fig.update_yaxes(title="Expected points lost  →  fewer", autorange="reversed")
        fig.update_layout(height=380, showlegend=False)
        st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)

# ------------------------------------------------------------------ method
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
