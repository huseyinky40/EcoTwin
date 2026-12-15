"""EcoTwin live digital-twin dashboard (Streamlit).

Reads the SQLite database written by backend/brain.py and refreshes every
two seconds. Shows the day as a 24-hour tariff ribbon, the floor plan with
the live state of each room, the latest decisions of EcoTwin, the power of
the day with the AI forecast, the tariff plan of the flexible loads and the
Wokwi ESP32 unit.

Usage: .venv/bin/streamlit run dashboard/app.py
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import config as C  # noqa: E402

DB = Path(os.environ.get("ECOTWIN_DB", ROOT / "data" / "ecotwin.db"))

# Palette: cool concrete paper, slate ink, one colour per tariff band, teal for EcoTwin
PAPER, SURFACE, INK, MUTED, LINE = "#eef2f3", "#ffffff", "#17242e", "#5e6b73", "#d5dde0"
TEAL = "#0f8577"
BAND = {"night": "#34407a", "day": "#e3a72f", "peak": "#c8442f"}
BAND_NAME = {"night": "Night", "day": "Day", "peak": "Peak"}
COLD, WARM = "#dce8f7", "#fbe3d3"
RULES = {"R1": "Empty room", "R2": "Daylight", "R3": "Window open", "R4": "Arrival", "R5": "AI pre-heat"}

st.set_page_config(page_title="EcoTwin Digital Twin", page_icon="🏢", layout="wide")

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@75..100,400..800&display=swap');
html, body, [class*="st-"], .stMarkdown, .stDataFrame {{ font-family: 'Archivo', system-ui, sans-serif; }}
.stApp {{ background: {PAPER}; }}
.block-container {{ padding-top: 1.6rem; max-width: 1280px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
h3 {{ font-weight: 700; font-size: 1.05rem !important; color: {INK}; margin: 1.4rem 0 .5rem 0 !important; }}
.et-num {{ font-variant-numeric: tabular-nums; font-stretch: 80%; }}

.et-top {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 1rem; }}
.et-title {{ font-size: 2.1rem; font-weight: 800; letter-spacing: -.02em; color: {INK}; line-height: 1; }}
.et-sub {{ color: {MUTED}; font-size: .95rem; margin-top: .35rem; }}
.et-clock {{ text-align: right; color: {INK}; }}
.et-clock .t {{ font-size: 2.6rem; font-weight: 700; line-height: 1; }}
.et-clock .d {{ color: {MUTED}; font-size: .9rem; }}

.et-ribbon {{ position: relative; margin: 1.9rem 0 .3rem 0; }}
.et-hours {{ display: grid; grid-template-columns: repeat(24, 1fr); gap: 2px; height: 34px; }}
.et-hours div {{ border-radius: 3px; }}
.et-hours div.past {{ opacity: .38; }}
.et-needle {{ position: absolute; top: -6px; width: 3px; height: 46px; background: {INK}; border-radius: 2px; }}
.et-needle span {{ position: absolute; top: -1.45rem; left: 50%; transform: translateX(-50%); white-space: nowrap;
  background: {INK}; color: white; font-size: .78rem; font-weight: 600; padding: 1px 7px; border-radius: 4px; }}
.et-ticks {{ position: relative; height: 12px; }}
.et-ticks i {{ position: absolute; top: 3px; width: 6px; height: 6px; margin-left: -3px; border-radius: 50%; background: {TEAL}; }}
.et-scale {{ display: grid; grid-template-columns: repeat(24, 1fr); color: {MUTED}; font-size: .72rem; }}
.et-legend {{ display: flex; gap: 1.2rem; color: {MUTED}; font-size: .82rem; margin-top: .35rem; flex-wrap: wrap; }}
.et-legend b {{ display: inline-block; width: 12px; height: 12px; border-radius: 3px; vertical-align: -1px; margin-right: 5px; }}

.et-stats {{ display: grid; grid-template-columns: repeat(5, 1fr); background: {SURFACE}; border: 1px solid {LINE};
  border-radius: 10px; margin-top: 1rem; }}
.et-stat {{ padding: .7rem 1rem; border-left: 1px solid {LINE}; }}
.et-stat:first-child {{ border-left: 0; }}
.et-stat .l {{ color: {MUTED}; font-size: .82rem; }}
.et-stat .v {{ color: {INK}; font-size: 1.55rem; font-weight: 700; }}
.et-stat .v small {{ font-size: .85rem; font-weight: 500; color: {MUTED}; margin-left: 3px; }}

.et-plan {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 8px; }}
.et-corridor {{ grid-column: 1 / -1; color: {MUTED}; font-size: .78rem; text-align: center; padding: 3px 0;
  border-top: 1px dashed {LINE}; border-bottom: 1px dashed {LINE}; }}
.et-room {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; padding: .55rem .7rem .6rem .7rem;
  position: relative; min-height: 132px; min-width: 0; overflow: hidden; }}
.et-room.occ {{ box-shadow: inset 4px 0 0 {TEAL}; }}
.et-room.win {{ border: 2px solid {BAND['peak']}; }}
.et-room .n {{ font-size: .85rem; font-weight: 600; color: {INK}; }}
.et-room .s {{ font-size: .75rem; color: {MUTED}; }}
.et-room .tmp {{ font-size: clamp(1.3rem, 2.2vw, 1.9rem); font-weight: 700; color: {INK}; line-height: 1.1; margin-top: .15rem; }}
.et-room .tmp small {{ font-size: .9rem; font-weight: 500; color: {MUTED}; }}
.et-icons {{ display: flex; gap: 5px; margin-top: .25rem; flex-wrap: wrap; }}
.et-icons span {{ display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 24px;
  border-radius: 6px; background: #f1f4f5; color: #b3bdc2; }}
.et-icons span.on {{ background: {INK}; color: white; }}
.et-icons span.light.on {{ background: {BAND['day']}; color: {INK}; }}
.et-icons span.ac.on {{ background: {TEAL}; }}
.et-icons span.win.on {{ background: {BAND['peak']}; }}
.et-icons svg {{ width: 15px; height: 15px; }}
.et-ai {{ margin-top: .45rem; }}
.et-ai .bar {{ position: relative; height: 5px; background: #e6ecee; border-radius: 3px; }}
.et-ai .bar b {{ position: absolute; left: 0; top: 0; bottom: 0; border-radius: 3px; background: {MUTED}; }}
.et-ai .bar b.hot {{ background: {TEAL}; }}
.et-ai .bar i {{ position: absolute; top: -3px; width: 2px; height: 11px; background: {INK}; }}
.et-ai .s {{ margin-top: 2px; }}
.et-key {{ color: {MUTED}; font-size: .8rem; margin-top: .5rem; }}

.et-feed {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 10px; padding: .3rem .9rem; }}
.et-ev {{ display: grid; grid-template-columns: 3.2rem 1fr; gap: .6rem; padding: .5rem 0; border-bottom: 1px solid #edf1f2; }}
.et-ev:last-child {{ border-bottom: 0; }}
.et-ev .tm {{ color: {MUTED}; font-size: .85rem; padding-top: 1px; }}
.et-ev .what {{ font-size: .9rem; color: {INK}; }}
.et-ev .why {{ font-size: .8rem; color: {MUTED}; margin-top: 1px; }}
.et-chip {{ display: inline-block; font-size: .72rem; font-weight: 600; padding: 0 6px; border-radius: 4px;
  border: 1px solid {LINE}; color: {MUTED}; margin-right: 5px; }}
.et-act-on {{ color: {TEAL}; font-weight: 700; }}
.et-act-off {{ color: {INK}; font-weight: 700; }}
.et-empty {{ color: {MUTED}; font-size: .9rem; padding: .8rem 0; }}

.et-dev {{ display: grid; grid-template-columns: minmax(0,1fr) minmax(0,2fr); gap: 8px; }}
.et-panel {{ display: grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap: 6px; }}
.et-panel .et-room {{ min-height: 0; padding: .45rem .6rem; }}
.et-panel .et-icons span {{ width: 22px; height: 22px; }}
.et-dev .et-room {{ min-height: 0; }}
.et-dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 4px; }}

@media (max-width: 900px) {{
  .et-plan {{ grid-template-columns: repeat(2, 1fr); }}
  .et-stats {{ grid-template-columns: repeat(2, 1fr); }}
  .et-stat {{ border-left: 0; border-top: 1px solid {LINE}; }}
}}
</style>
"""

ICON = {
    "person": '<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="7" r="4"/><path d="M4 21c0-4.4 3.6-8 8-8s8 3.6 8 8z"/></svg>',
    "light": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2zM9 19h6v1.5a1.5 1.5 0 0 1-1.5 1.5h-3A1.5 1.5 0 0 1 9 20.5z"/></svg>',
    "ac": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 3v18M4.2 7.5l15.6 9M4.2 16.5l15.6-9"/></svg>',
    "win": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><rect x="4" y="3" width="16" height="18" rx="1.5"/><path d="M12 3v18M4 12h8"/></svg>',
}


def html(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    if not DB.exists():
        return pd.DataFrame()
    with sqlite3.connect(DB) as con:
        try:
            return pd.read_sql_query(sql, con, params=params)
        except Exception:  # table not created yet
            return pd.DataFrame()


# ---------------------------------------------------------------- pieces
def ribbon(now: int, decisions: pd.DataFrame) -> str:
    """The day on one line: each hour coloured by its tariff, a needle at the
    current time and a dot for every EcoTwin decision made today."""
    mod = now % 1440
    hours = "".join(
        f'<div class="{"past" if (h + 1) * 60 <= mod else ""}" style="background:{BAND[C.tariff_band(h)]}" '
        f'title="{h:02d}:00 {BAND_NAME[C.tariff_band(h)]} tariff, {C.PRICE[C.tariff_band(h)]:.2f} TL/kWh"></div>'
        for h in range(24))
    ticks = ""
    if not decisions.empty:
        mins = sorted(set(decisions.minute % 1440))
        ticks = "".join(f'<i style="left:{100 * m / 1440:.2f}%"></i>' for m in mins)
    band = C.tariff_band(mod // 60)
    scale = "".join(f"<span>{h:02d}</span>" if h % 3 == 0 else "<span></span>" for h in range(24))
    legend = "".join(f'<span><b style="background:{BAND[k]}"></b>{BAND_NAME[k]} {C.PRICE[k]:.2f} TL/kWh</span>'
                     for k in ("night", "day", "peak"))
    return (f'<div class="et-ribbon"><div class="et-hours">{hours}</div>'
            f'<div class="et-needle" style="left:calc({100 * mod / 1440:.2f}% - 1px)">'
            f'<span style="{"left:auto;right:0;transform:none" if mod > 1260 else "left:0;transform:none" if mod < 180 else ""}">'
            f'{BAND_NAME[band]} tariff now</span></div></div>'
            f'<div class="et-ticks">{ticks}</div><div class="et-scale">{scale}</div>'
            f'<div class="et-legend">{legend}<span><b style="background:{TEAL};border-radius:50%"></b>'
            f'EcoTwin decision</span></div>')


def stats(items: list[tuple[str, str, str]]) -> str:
    return '<div class="et-stats">' + "".join(
        f'<div class="et-stat"><div class="l">{label}</div><div class="v et-num">{value}<small>{unit}</small></div></div>'
        for label, value, unit in items) + "</div>"


def icons(person: bool, light: bool, ac: bool, win: bool) -> str:
    def one(key: str, on: bool, title: str) -> str:
        return f'<span class="{key} {"on" if on else ""}" title="{title}">{ICON[key]}</span>'
    return ('<div class="et-icons">' + one("person", person, "People in the room") + one("light", light, "Light")
            + one("ac", ac, "Air conditioner") + one("win", win, "Window") + "</div>")


def room_tile(name: str, r, occupied: bool, still: bool, p_ai: float | None) -> str:
    t = float(r.temp)
    bg = COLD if t < C.COMFORT_MIN_C else WARM if t > C.COMFORT_MAX_C else SURFACE
    cls = "et-room" + (" occ" if occupied else "") + (" win" if r.window else "")
    state = "People in (AI: sitting still)" if still else "People in" if occupied else "Empty"
    ai = ""
    if p_ai is not None:
        hot = p_ai >= C.PREHEAT_P
        ai = (f'<div class="et-ai"><div class="bar"><b class="{"hot" if hot else ""}" style="width:{100 * p_ai:.0f}%"></b>'
              f'<i style="left:{100 * C.PREHEAT_P:.0f}%"></i></div>'
              f'<div class="s">Next 90 min: {100 * p_ai:.0f}%</div></div>')
    return (f'<div class="{cls}" style="background:{bg}"><div class="n">{escape(name)}</div>'
            f'<div class="s">{state} · {r.power_w:.0f} W</div>'
            f'<div class="tmp et-num">{t:.1f}<small>°C</small></div>'
            f'{icons(occupied, bool(r.light), bool(r.ac), bool(r.window))}{ai}</div>')


def wokwi_linked() -> set[str]:
    """Rooms of the building whose sensors come from the running Wokwi board."""
    rows = query("SELECT room, MAX(ts) AS ts FROM device_telemetry GROUP BY room")
    return {C.DEVICE_LINK[r.room] for r in rows.itertuples()
            if r.room in C.DEVICE_LINK and time.time() - r.ts < C.LINK_TIMEOUT_S}


def floor_plan(latest: pd.DataFrame, last_motion: dict[str, int], now: int,
               ai: dict[str, float] | None, occ: dict[str, float] | None) -> str:
    tiles = []
    for i, (rid, name, _kind) in enumerate(C.ROOMS):
        if i == 5:
            tiles.append('<div class="et-corridor">Corridor</div>')
        row = latest[latest.room == rid]
        if row.empty:
            tiles.append(f'<div class="et-room"><div class="n">{escape(name)}</div><div class="s">No data</div></div>')
            continue
        moving = now - last_motion.get(rid, -10**6) < C.VACANCY_MIN
        still = not moving and occ is not None and occ.get(rid, 0.0) >= C.OCCUPIED_P
        label = f"{name} (Wokwi)" if rid in wokwi_linked() else name
        tiles.append(room_tile(label, row.iloc[0], moving or still, still, (ai or {}).get(rid)))
    return '<div class="et-plan">' + "".join(tiles) + "</div>"


def feed(decisions: pd.DataFrame, n: int = 9) -> str:
    if decisions.empty:
        return '<div class="et-feed"><div class="et-empty">No decisions yet today. They appear here as EcoTwin acts.</div></div>'
    rows = []
    for _, d in decisions.head(n).iterrows():
        on = d.action.endswith("ON")
        device, _, verb = d.action.partition(" ")
        rows.append(
            f'<div class="et-ev"><div class="tm et-num">{escape(str(d.clock).split(" ")[-1])}</div><div>'
            f'<div class="what"><span class="et-chip">{escape(d.rule)} {RULES.get(d.rule, "")}</span>'
            f'{escape(d["name"])}: {escape({"AC": "AC", "LIGHT": "light"}.get(device, device.lower()))} '
            f'<span class="{"et-act-on" if on else "et-act-off"}">{escape(verb.lower() or d.action)}</span></div>'
            f'<div class="why">{escape(d.reason)}</div></div></div>')
    return '<div class="et-feed">' + "".join(rows) + "</div>"


def power_chart(today: pd.DataFrame, fc: pd.DataFrame | None, now: int) -> go.Figure:
    s = today.groupby("minute", as_index=False)["power_w"].sum()
    s["h"] = (s.minute % 1440) / 60
    s["kw"] = s.power_w / 1000
    fig = go.Figure()
    for h in range(24):                      # tariff bands behind the curve, as in the ribbon
        fig.add_vrect(x0=h, x1=h + 1, fillcolor=BAND[C.tariff_band(h)], opacity=0.08, line_width=0, layer="below")
    fig.add_trace(go.Scatter(x=s.h, y=s.kw, mode="lines", line=dict(color=TEAL, width=2.4), fill="tozeroy",
                             fillcolor="rgba(15,133,119,0.12)", name="Measured",
                             hovertemplate="%{y:.2f} kW<extra>measured</extra>"))
    if fc is not None and not fc.empty:
        fig.add_trace(go.Scatter(x=fc.clock_hour + 0.5, y=fc.kwh, mode="lines+markers",
                                 line=dict(color=INK, width=1.6, dash="dot"), marker=dict(size=5),
                                 name="AI forecast (hourly)", hovertemplate="%{y:.2f} kW<extra>forecast</extra>"))
    fig.add_vline(x=(now % 1440) / 60, line=dict(color=INK, width=1.5))
    fig.update_layout(height=270, margin=dict(l=8, r=8, t=8, b=8), plot_bgcolor=SURFACE, paper_bgcolor=SURFACE,
                      font=dict(family="Archivo, system-ui, sans-serif", color=MUTED, size=12),
                      yaxis=dict(title="Floor power (kW)", gridcolor="#e8edef", rangemode="tozero", zeroline=False),
                      xaxis=dict(range=[0, 24], tickvals=list(range(0, 25, 3)),
                                 ticktext=[f"{h:02d}:00" for h in range(0, 25, 3)], showgrid=False),
                      legend=dict(orientation="h", y=1.1, x=0), hovermode="x")
    return fig


def flex_section() -> None:
    """Flexible loads: tonight's tariff plan, its savings and the live status."""
    st.subheader("Flexible loads tonight")
    plan_df = query("SELECT fid, name, slot, clock_hour, on_ FROM flex_plan ORDER BY fid, slot")
    status = query("SELECT loads, power_w FROM flex_status ORDER BY minute DESC LIMIT 1")
    live_loads = json.loads(status.loads.iloc[0]) if not status.empty else {}
    if plan_df.empty:
        html(f'<div class="et-feed"><div class="et-empty">EcoTwin plans the electric cars, the water heater and '
             f'the dishwasher every workday at {C.PLAN_HOUR}:00, moving them out of the peak tariff.</div></div>')
        return
    rows, total_plan, total_asap = [], 0.0, 0.0
    for fid, g in plan_df.groupby("fid", sort=False):
        spec = C.FLEX_LOADS[fid]
        run = g[g.on_ == 1].clock_hour.tolist()
        cost = sum(spec["power"] * C.PRICE[C.tariff_band(h)] for h in run)
        asap_hours = [(spec["request"] + k) % 24 for k in range(spec["hours"])]
        cost0 = sum(spec["power"] * C.PRICE[C.tariff_band(h)] for h in asap_hours)
        total_plan, total_asap = total_plan + cost, total_asap + cost0
        now_ = live_loads.get(fid, {})
        cells = "".join(
            f'<div title="{h:02d}:00" style="background:{BAND[C.tariff_band(h)] if h in run else "#e6ecee"}"></div>'
            for h in [(C.PLAN_HOUR + k) % 24 for k in range(24)])
        state = ("running" if now_.get("on") else f"waiting, {now_['left_min']} min to go" if now_.get("left_min")
                 else "done")
        rows.append(f'<div class="et-ev" style="grid-template-columns: 11rem 1fr 7rem"><div class="what">'
                    f'{escape(g.name.iloc[0])}<div class="why">{spec["power"]} kW, {state}</div></div>'
                    f'<div class="et-hours" style="height:20px;align-self:center">{cells}</div>'
                    f'<div class="what et-num" style="text-align:right">{cost:.0f} TL'
                    f'<div class="why">instead of {cost0:.0f}</div></div></div>')
    saved = total_asap - total_plan
    pct = f"{100 * saved / total_asap:.0f}" if total_asap else "0"
    html(stats([("Planned cost tonight", f"{total_plan:.0f}", "TL"), ("If started at once", f"{total_asap:.0f}", "TL"),
                ("Saved by the plan", f"{saved:.0f}", "TL"), ("Saving", pct, "%"),
                ("Plan made at", f"{C.PLAN_HOUR}:00", "")]))
    html(f'<div class="et-key">Each bar runs from {C.PLAN_HOUR}:00 to {C.PLAN_HOUR}:00 the next day; '
         'coloured hours are when the load runs, in the colour of that tariff.</div>')
    html('<div class="et-feed" style="margin-top:.5rem">' + "".join(rows) + "</div>")


# ---------------------------------------------------------------- page
html(CSS)


@st.fragment(run_every="2s")
def live() -> None:
    latest_minute = query("SELECT MAX(minute) AS m FROM telemetry")
    if latest_minute.empty or pd.isna(latest_minute.m.iloc[0]):
        html('<div class="et-title">EcoTwin</div>')
        st.info("Waiting for data from the building. Start the broker, the brain and the simulator with run_demo.sh.")
        return
    now = int(latest_minute.m.iloc[0])
    day_start = (now // 1440) * 1440
    # newest row of every room (rows of the current minute may still be arriving)
    latest = query("SELECT * FROM telemetry WHERE minute >= ? ORDER BY minute", (now - 3,))
    latest = latest.drop_duplicates("room", keep="last")
    lm = query("SELECT room, MAX(minute) AS m FROM telemetry WHERE motion = 1 GROUP BY room")
    last_motion = dict(zip(lm.room, lm.m)) if not lm.empty else {}
    today = query("SELECT minute, clock, room, power_w FROM telemetry WHERE minute >= ?", (day_start,))
    ai_df = query("SELECT room, p FROM ai_pred")
    ai = dict(zip(ai_df.room, ai_df.p)) if not ai_df.empty else None
    occ_df = query("SELECT room, p FROM occ_pred")
    occ = dict(zip(occ_df.room, occ_df.p)) if not occ_df.empty else None
    decisions = query("SELECT minute, clock, name, rule, action, reason FROM decisions "
                      "WHERE minute >= ? ORDER BY rowid DESC", (day_start,))
    clock = latest.loc[latest.minute.idxmax(), "clock"]

    today_e = today.copy()
    today_e["kwh"] = today_e.power_w / 1000 / 60
    today_e["price"] = ((today_e.minute % 1440) // 60).map(lambda h: C.PRICE[C.tariff_band(h)])
    kwh = today_e.kwh.sum()
    cost = (today_e.kwh * today_e.price).sum()
    occupied = sum(now - last_motion.get(rid, -10**6) < C.VACANCY_MIN
                   or (occ or {}).get(rid, 0.0) >= C.OCCUPIED_P for rid, _, _ in C.ROOMS)
    day, hm = clock.split(" ")
    days = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday", "Thu": "Thursday", "Fri": "Friday",
            "Sat": "Saturday", "Sun": "Sunday"}

    html(f'<div class="et-top"><div><div class="et-title">EcoTwin</div>'
         f'<div class="et-sub">Live digital twin of a 10-room office floor in Istanbul</div></div>'
         f'<div class="et-clock"><div class="t et-num">{hm}</div><div class="d">{days.get(day, day)}, simulated time</div></div></div>')
    html(ribbon(now, decisions))
    html(stats([("Power now", f"{latest.power_w.sum() / 1000:.2f}", "kW"),
                ("Energy today", f"{kwh:.1f}", "kWh"),
                ("Cost today", f"{cost:.0f}", "TL"),
                ("CO₂ today", f"{kwh * C.CO2_KG_PER_KWH:.1f}", "kg"),
                ("Rooms in use", f"{occupied}", f"of {len(C.ROOMS)}")]))

    left, right = st.columns([2.15, 1], gap="medium")
    with left:
        st.subheader("Floor plan")
        html(floor_plan(latest, last_motion, now, ai, occ))
        html(f'<div class="et-key">Teal edge: people in the room. Red frame: window open. Blue tint: below '
             f'{C.COMFORT_MIN_C:.0f} °C, orange tint: above {C.COMFORT_MAX_C:.0f} °C. The bar is the AI\'s chance '
             f'that the room is used in the next 90 minutes; past the tick ({100 * C.PREHEAT_P:.0f}%) EcoTwin '
             f'starts heating or cooling it in advance.</div>')
    with right:
        st.subheader("What EcoTwin did")
        html(feed(decisions))

    st.subheader("Floor power today")
    fc = query("SELECT hour, clock_hour, kwh FROM forecast WHERE hour >= ? AND hour < ? ORDER BY hour",
               (day_start // 60, day_start // 60 + 24))
    if not fc.empty:
        rest = fc[fc.hour > now // 60].kwh.sum()
        html(f'<div class="et-key" style="margin:0 0 .4rem 0">Measured so far plus the AI forecast for the rest of '
             f'the day: <b>{kwh + rest:.0f} kWh</b>, {(kwh + rest) * C.CO2_KG_PER_KWH:.0f} kg CO₂.</div>')
    st.plotly_chart(power_chart(today, fc, now), width="stretch", config={"displayModeBar": False})

    flex_section()


live()


@st.fragment(run_every="2s")
def wokwi_unit() -> None:
    """The Wokwi ESP32 board: its room linked to the building and its LED panel."""
    st.subheader("Wokwi ESP32 board, real time")
    rows = query("SELECT d.* FROM device_telemetry d JOIN (SELECT room, MAX(ts) AS ts FROM device_telemetry "
                 "GROUP BY room) m ON d.room = m.room AND d.ts = m.ts ORDER BY d.room")
    if rows.empty:
        html('<div class="et-feed"><div class="et-empty">No data from the ESP32 yet. Start the simulation on '
             'wokwi.com (see presentation/demo-rehberi.md) and the board appears here.</div></div>')
        return
    names = {rid: n for rid, n, _ in C.ROOMS}
    tiles = []
    for dev, name in C.DEVICE_ROOMS.items():
        r = rows[rows.room == dev]
        if r.empty:
            tiles.append(f'<div class="et-room"><div class="n">{escape(name)}</div><div class="s">No data</div></div>')
            continue
        r = r.iloc[0]
        online = time.time() - r.ts < C.LINK_TIMEOUT_S
        src = C.DEVICE_LINK.get(dev)
        note = (f"Its motion sensor and window switch are the sensors of {escape(names[src])} "
                "in the virtual building; EcoTwin's decisions come back to its relays."
                if online and src else "Offline: the room is simulated as usual.")
        tiles.append(
            f'<div class="et-room {"occ" if r.motion else ""} {"win" if r.window else ""}">'
            f'<div class="n">{escape(name)}</div>'
            f'<div class="s"><span class="et-dot" style="background:{TEAL if online else LINE}"></span>'
            f'{"online" if online else "offline"}</div>'
            f'{icons(bool(r.motion), bool(r.light), bool(r.ac), bool(r.window))}'
            f'<div class="s" style="margin-top:.35rem">{note}</div></div>')
    mir = query("SELECT room, src, light, ac FROM device_mirror")
    cells = []
    for dev, src in C.DEVICE_MIRROR.items():
        m = mir[mir.room == dev]
        light, ac = (bool(m.iloc[0].light), bool(m.iloc[0].ac)) if not m.empty else (False, False)
        cells.append(f'<div class="et-room"><div class="n">{escape(names[src])}</div>'
                     '<div class="et-icons">'
                     f'<span class="light {"on" if light else ""}" title="Light">{ICON["light"]}</span>'
                     f'<span class="ac {"on" if ac else ""}" title="Air conditioner">{ICON["ac"]}</span></div></div>')
    panel = ('<div><div class="s" style="margin-bottom:.3rem">Lights and ACs on the board, copied from the '
             'virtual building</div><div class="et-panel">' + "".join(cells) + "</div></div>")
    html('<div class="et-dev">' + "".join(tiles) + panel + "</div>")
    linked = tuple(C.DEVICE_LINK.values())
    dec = query(f"SELECT minute, clock, name, rule, action, reason FROM decisions WHERE room IN "
                f"({','.join('?' * len(linked))}) ORDER BY minute DESC LIMIT 5", linked)
    if not dec.empty:
        html('<div style="margin-top:.5rem">' + feed(dec, 5) + "</div>")


wokwi_unit()
