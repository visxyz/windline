"""WINDLINE — nationwide US weather platform.

Top-bar navigation like a consumer weather site: brand, location search and
settings live in the header; the nine pages (Today · Hourly · 10 Day · Rain ·
Wind · Models · Radar · History · About) are one row of pills beneath it.
Two themes: Black and White.

Forecast source: Open-Meteo (°F, mph, in). Alerts: National Weather Service.
Radar: RainViewer public frames (keyless, cleaned) with an IEM NEXRAD fallback.
Themes, radar animation and opacity are adjustable in Settings.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from windline import archive, charts, data, process
from windline import theme as ui

st.set_page_config(page_title="WINDLINE — Weather",
                   page_icon=str(ui.FAVICON), layout="wide", initial_sidebar_state="collapsed")

# ------------------------------------------------------------------ settings
SETTINGS = ui.load_settings()
ui.render_css(ui.THEMES[SETTINGS["theme"]])
charts.set_palette(ui.THEMES[SETTINGS["theme"]]["chart"])
archive.init_db()

DEFAULT_PLACE = {"name": "Bangor, Maine", "label": "Bangor, Maine, USA", "lat": 44.8012,
                 "lon": -68.7778, "timezone": "auto"}
NAV_GROUPS = [("Forecast", ["Today", "Hourly", "10 Day"]),
              ("In depth", ["Rain", "Wind", "Models"]),
              ("Radar & maps", ["Radar"]),
              ("More", ["History", "About"])]
PAGES = [p for _, items in NAV_GROUPS for p in items]
_PAGE_ALIASES = {"Command Center": "Today", "Hourly Timeline": "Hourly",
                 "Precipitation Lab": "Rain", "10-Day Outlook": "10 Day",
                 "Wind Intelligence": "Wind", "Model Desk": "Models",
                 "Live Radar": "Radar"}

if "place" not in st.session_state:
    st.session_state.place = DEFAULT_PLACE.copy()
if "page" not in st.session_state:
    st.session_state.page = "Today"

# --- first visit: detect the visitor's nearest location (browser GPS with an
# IP-based fallback). One attempt per session; never overrides a choice the
# visitor already made. The fix is carried in the ?geo= query param, applied
# once, then stripped from the URL.
def _apply_geo_params() -> bool:
    qp = st.query_params
    geo_raw = qp.get("geo")
    if not geo_raw:
        return False
    try:
        glat, glon = (float(v) for v in geo_raw.split(","))
        if not (-90 <= glat <= 90 and -180 <= glon <= 180):
            raise ValueError
        st.session_state.place = {"name": (qp.get("gn") or "My location"),
                                  "label": (qp.get("gn") or "My location"),
                                  "lat": round(glat, 4), "lon": round(glon, 4), "timezone": "auto"}
        return True
    except ValueError:
        return False
    finally:
        st.session_state["geo_done"] = True
        for k in ("geo", "gn"):
            if k in st.query_params:
                del st.query_params[k]

if st.session_state.place["name"] == DEFAULT_PLACE["name"] and not st.session_state.get("geo_done"):
    if _apply_geo_params():
        st.session_state["geo_toast"] = st.session_state.place["name"]
        st.rerun()  # reload the page fully on the detected place
    elif not st.session_state.get("geo_tried"):
        st.session_state["geo_tried"] = True
        components.html((Path(__file__).parent / "components" / "geo" / "index.html").read_text(encoding="utf-8"),
                        height=0, scrolling=False)
if st.session_state.pop("geo_toast", None):
    st.toast(f"📍 Using the location closest to you: {st.session_state.place['name']} — search to change it.")

# ================================================================== top bar
def _do_search() -> None:
    """text_input on_change: resolve the typed query into the active place."""
    q = (st.session_state.get("loc_q") or "").strip()
    if not q:
        return
    cands, err = data.resolve_location(q)
    if err:
        st.session_state.search_error = err
    elif cands:
        if len(cands) == 1:
            st.session_state.place = cands[0]
            st.session_state.candidates = None
            data.fetch_forecast.clear()
            st.rerun()
        else:
            st.session_state.candidates = cands
            st.session_state.search_error = None
    else:
        st.session_state.search_error = "No matches found."

if st.session_state.page not in PAGES:
    st.session_state.page = _PAGE_ALIASES.get(st.session_state.page, "Today")
place = st.session_state.place

hdr = st.columns([195, 660, 205, 105, 125], vertical_alignment="center")
with hdr[0]:
    st.markdown(
        "<div class='wl-brand wl-brandbox'><div class='wl-mark'>"
        "<svg width='21' height='21' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
        "stroke-width='2' stroke-linecap='round'>"
        "<path d='M5 7.5h8'/><circle cx='16' cy='7.5' r='1.6' fill='currentColor' stroke='none'/>"
        "<path d='M5 12h13.5'/><path d='M5 16.5h9.5'/></svg></div><div>"
        "<div class='wl-name'>WINDLINE</div><div class='wl-tag'>WEATHER MADE CLEAR</div>"
        "</div></div>", unsafe_allow_html=True)
with hdr[1]:
    if "nav_ready" not in st.session_state:  # first run only — never override a click
        st.session_state["nav"] = st.session_state.page
        st.session_state.nav_ready = True
    sel = st.pills("Navigation", PAGES, key="nav", label_visibility="collapsed")
    if sel:
        st.session_state.page = sel[0] if isinstance(sel, (list, tuple)) else sel
with hdr[2]:
    st.text_input("Location", key="loc_q", placeholder="City, state · ZIP · lat, lon",
                  on_change=_do_search, label_visibility="collapsed")
with hdr[3]:
    if st.button("↻ Refresh", help="Clear cached forecasts and refetch for the active area"):
        data.fetch_forecast.clear()
        for m in ("gfs_hrrr", "gfs_global", "ecmwf_ifs025", "ncep_nbm_conus"):
            data.fetch_model_forecast.clear(place["lat"], place["lon"], place["timezone"], m)
        st.rerun()
with hdr[4]:
    with st.popover("⚙ Settings", use_container_width=True):
        new_theme = st.segmented_control("Theme", list(ui.THEMES), default=SETTINGS["theme"])
        new_op = st.slider("Radar intensity", 20, 100, SETTINGS["radar_opacity"], 5,
                           help="Radar layer opacity on the map")
        new_speed = st.selectbox("Radar animation speed", ["Slow", "Normal", "Fast"],
                                 index=["Slow", "Normal", "Fast"].index(SETTINGS["radar_speed"]))
        if (new_theme and new_theme != SETTINGS["theme"]) or new_op != SETTINGS["radar_opacity"] \
                or new_speed != SETTINGS["radar_speed"]:
            SETTINGS.update({"theme": new_theme or SETTINGS["theme"],
                             "radar_opacity": new_op, "radar_speed": new_speed})
            ui.save_settings(SETTINGS)
            st.rerun()

# slim status row: where you're looking at + live indicator
srow = st.columns([1, 130])
with srow[0]:
    st.markdown("<div class='wl-topbar' style='margin:0 0 10px'>"
                f"<span class='wl-pill'><span class='dot'></span>{ui.esc(place['name'])} · {place['lat']:.3f}, {place['lon']:.3f}</span>"
                "</div>", unsafe_allow_html=True)
with srow[1]:
    st.markdown("<div class='wl-topbar' style='margin:0 0 10px;justify-content:flex-end'>"
                "<span class='wl-pill'><span class='dot'></span>Live data</span>"
                "</div>", unsafe_allow_html=True)

_search_error = st.session_state.get("search_error")
if _search_error:
    st.markdown(f"<div class='wl-note' style='margin-bottom:8px'>{ui.esc(_search_error)}</div>", unsafe_allow_html=True)
cands = st.session_state.get("candidates") or []
if cands:
    labels = [c["name"] for c in cands]
    crow = st.columns([5, 1], vertical_alignment="center")
    with crow[0]:
        pick = st.selectbox(f"{len(cands)} matches — pick one", labels, key="candidate_pick")
    with crow[1]:
        if st.button("Use this location", key="use_candidate"):
            st.session_state.place = cands[labels.index(pick)]
            st.session_state.candidates = None
            data.fetch_forecast.clear()
            st.rerun()

place = st.session_state.place

# ================================================================== context
@st.cache_data(ttl=600, show_spinner=False)
def _load(place_key: tuple, lat: float, lon: float, tz: str) -> dict:
    return data.fetch_forecast(lat, lon, tz)


@st.cache_data(ttl=300, show_spinner=False)
def _alerts(lat: float, lon: float) -> dict:
    return data.fetch_alerts(lat, lon)


try:
    raw = _load((place["lat"], place["lon"]), place["lat"], place["lon"], place["timezone"])
    ctx = data.prepare(raw)
except Exception as ex:
    st.markdown("<div class='wl-note'>🛰️ <b>The forecast service didn’t respond properly just now.</b> "
                "This is a temporary upstream hiccup — your data isn’t gone. Try again in a moment.</div>",
                unsafe_allow_html=True)
    st.caption(f"Details: {ex}")
    if st.button("↻ Retry now", key="retry_feed"):
        data.fetch_forecast.clear()
        st.rerun()
    st.stop()

current, hourly, daily, now = ctx["current"], ctx["hourly"], ctx["daily"], ctx["now"]
up = data.upcoming(hourly, now)
utc_off = int(raw.get("utc_offset_seconds") or 0)

# --- archive this visit (throttled; existing records are always preserved)
try:
    if not hourly.empty and now is not None:
        archive.save_snapshot(
            location=place["name"], lat=place["lat"], lon=place["lon"],
            temp=current.get("temperature_2m"), gust_mph=current.get("wind_gusts_10m"),
            wind_mph=current.get("wind_speed_10m"), precip_in=current.get("precipitation"),
            pop_pct=float(pd.to_numeric(up.get("precipitation_probability"), errors="coerce").dropna().iloc[0])
            if not up.empty and pd.notna(up["precipitation_probability"]).any() else None,
            saved_at_utc=datetime.now(timezone.utc).isoformat())

        pts = []
        for _, r in up.head(24).iterrows():
            if pd.isna(r["time"]):
                continue
            pts.append({
                "saved_at_utc": datetime.now(timezone.utc).isoformat(),
                "valid_time_utc": (pd.Timestamp(r["time"]) - pd.Timedelta(seconds=utc_off)).tz_localize("UTC").isoformat(),
                "lead_hours": (r["time"] - now).total_seconds() / 3600,
                "forecast_temp_f": r.get("temperature_2m"),
                "forecast_gust_mph": r.get("wind_gusts_10m"),
                "forecast_wind_mph": r.get("wind_speed_10m"),
                "forecast_precip_in": r.get("precipitation"),
                "forecast_rain_in": r.get("rain"),
                "forecast_snow_in": r.get("snowfall"),
                "forecast_pop_pct": r.get("precipitation_probability"),
            })
        archive.save_forecast_runs("open-meteo-best-match", place["name"], place["lat"], place["lon"], pts)
except sqlite3.Error:
    pass

condition, icon = process.wx(current.get("weather_code"))
ALERTS = _alerts(place["lat"], place["lon"])


# ================================================================== shared helpers
def alerts_panel(limit: int | None = None) -> None:
    if not ALERTS.get("ok"):
        st.markdown(ui.state_panel("⚠", "Alert service unavailable", ALERTS.get("reason", "")), unsafe_allow_html=True)
        return
    items = ALERTS.get("alerts", [])
    if not items:
        st.markdown("<div class='wl-note'>✔ <b>No active alerts</b> for this exact spot right now. "
                    "Nearby counties can still be under an alert — check your local NWS office.</div>",
                    unsafe_allow_html=True)
        return
    for a in (items if limit is None else items[:limit]):
        st.markdown(
            f"<div class='wl-alert'><div class='ic'>🚨</div><div>"
            f"<div class='evt'>{ui.esc(a['event'])}<span class='sev'>{ui.esc(a['severity'].upper())}</span></div>"
            f"<div class='body'>{ui.esc(a['headline'] or a['event'])}</div>"
            f"<div class='when'>{ui.esc(a['senderName'])} · effective {ui.esc(a['effective'][:16].replace('T', ' '))}"
            f" · expires {ui.esc(a['expires'][:16].replace('T', ' '))}</div></div></div>",
            unsafe_allow_html=True)


def kpi_row(items: list[tuple[str, str, str]]) -> None:
    cells = "".join(
        f"<div class='wl-kpi'><div class='lab'>{ui.esc(lab)}</div><div class='val'>{val}</div>"
        f"<div class='sub'>{ui.esc(sub)}</div></div>"
        for lab, val, sub in items)
    st.markdown(f"<div class='wl-kpis'>{cells}</div>", unsafe_allow_html=True)


def hour_strip(df: pd.DataFrame, hours: int = 12, mark_now: bool = True) -> None:
    if df.empty:
        st.markdown(ui.state_panel("🕒", "No hourly data available for this location yet"), unsafe_allow_html=True)
        return
    cards = []
    for i, (_, r) in enumerate(df.head(hours).iterrows()):
        _, ic = process.wx(r.get("weather_code"))
        now_tag = " now" if (mark_now and i == 0) else ""
        cards.append(
            f"<div class='wl-hc{now_tag}'><div class='t'>{ui.esc(process.label(r['time'], '%I %p'))}</div>"
            f"<div class='ic'>{ic}</div><div class='v'>{ui.esc(process.fmt(r.get('temperature_2m'), '°'))}</div>"
            f"<div class='g'>Gust {ui.esc(process.fmt(r.get('wind_gusts_10m'), ' mph'))}</div>"
            f"<div class='p'>PoP {ui.esc(process.fmt(r.get('precipitation_probability'), '%'))}</div></div>")
    st.markdown(f"<div class='wl-strip'>{''.join(cards)}</div>", unsafe_allow_html=True)


def page_header(title: str, subtitle: str) -> None:
    st.markdown(f"<div class='wl-topbar' style='margin:2px 0 16px'><div><div class='wl-pagetitle'>{ui.esc(title)}</div>"
                f"<div class='wl-pagesub'>{ui.esc(subtitle)}</div></div></div>", unsafe_allow_html=True)


def pop_chip(pop):
    """Colored chance chip: gray (unlikely) → blue (maybe) → warm (likely)."""
    try:
        p = float(pop)
    except (TypeError, ValueError):
        return "<span class='chip' style='background:var(--panel3)'>—</span>"
    if pd.isna(p):
        return "<span class='chip' style='background:var(--panel3)'>—</span>"
    if p < 20:
        color = "var(--dim)"
    elif p < 50:
        color = "var(--blue)"
    elif p < 75:
        color = "var(--warn)"
    else:
        color = "var(--red)"
    return ui.value_chip(f"{p:.0f}%", color)


BARE_CONFIG = {"displayModeBar": False}


def plot(fig, height: int):
    st.plotly_chart(fig, config=BARE_CONFIG, width="stretch")


page = st.session_state.page

# ================================================================== COMMAND CENTER
if page == "Today":
    page_header("Today", f"Current conditions, alerts and the next 12 hours for {place['name']}.")
    today = daily.iloc[0] if not daily.empty else {}
    local_date = now.strftime("%A, %B %d") if now is not None else datetime.now().strftime("%A, %B %d")
    hi = process.fmt(today.get("temperature_2m_max"), "°F") if hasattr(today, "get") else "—"
    lo = process.fmt(today.get("temperature_2m_min"), "°F") if hasattr(today, "get") else "—"
    st.markdown(
        f"<div class='wl-hero'><div class='wl-eyebrow'>{ui.esc(local_date.upper())}</div>"
        f"<div class='place'>⌖ {ui.esc(place['name'])}"
        f"<span class='lt'>Local time {ui.esc(now.strftime('%I:%M %p').lstrip('0') if now is not None else '—')}</span></div>"
        f"<div class='mainrow'><div class='temp'>{ui.esc(process.fmt(current.get('temperature_2m'), '°'))}</div>"
        f"<div class='condcol'><div class='wxicon'>{icon}</div><div class='cond'>{ui.esc(condition)}</div></div></div>"
        f"<div class='statline'>"
        f"<div class='stat'><div class='sl'>Feels like</div><div class='sv'>{ui.esc(process.fmt(current.get('apparent_temperature'), '°F'))}</div></div>"
        f"<div class='stat'><div class='sl'>High</div><div class='sv'>{ui.esc(hi)}</div></div>"
        f"<div class='stat'><div class='sl'>Low</div><div class='sv'>{ui.esc(lo)}</div></div>"
        f"<div class='stat'><div class='sl'>Wind</div><div class='sv'>{ui.esc(process.fmt(current.get('wind_speed_10m'), ' mph'))}</div></div>"
        f"<div class='stat'><div class='sl'>Humidity</div><div class='sv'>{ui.esc(process.fmt(current.get('relative_humidity_2m'), '%'))}</div></div>"
        f"<div class='stat'><div class='sl'>Rain next hr</div><div class='sv'>{ui.esc(process.fmt(current.get('precipitation'), ' in', 2))}</div></div>"
        f"</div></div>", unsafe_allow_html=True)

    st.markdown(ui.section("Active alerts", "National Weather Service"), unsafe_allow_html=True)
    alerts_panel(limit=3)

    st.markdown(ui.section("Right now"), unsafe_allow_html=True)
    kpi_row([
        ("Wind", f"{ui.esc(process.fmt(current.get('wind_speed_10m')))} <small>mph</small>",
         f"From the {ui.esc(process.direction(current.get('wind_direction_10m')))}"),
        ("Gusts", f"{ui.esc(process.fmt(current.get('wind_gusts_10m')))} <small>mph</small>", "Peak so far"),
        ("Humidity", f"{ui.esc(process.fmt(current.get('relative_humidity_2m')))} <small>%</small>",
         f"Dew point {ui.esc(process.fmt(current.get('dew_point_2m'), ' °F', 1))}"),
        ("Pressure", f"{ui.esc(process.fmt(current.get('pressure_msl')))} <small>hPa</small>", "Sea level"),
    ])

    st.markdown(ui.section("Next 12 hours", "Temperature · gusts in mph · chance of rain"), unsafe_allow_html=True)
    hour_strip(up, 12)

    st.markdown(ui.section("Rain coming?", "Bars show how much — the line shows how likely"), unsafe_allow_html=True)
    if not up.empty and pd.notna(up.get("precipitation", pd.Series(dtype=float))).any():
        plot(charts.precip_chart(up.head(24), 310), 310)
        st.markdown(f"<div class='wl-note'>{ui.tip('How much?', 'Rainfall (in) is the expected amount of rain for that hour — inches of liquid water.')} "
                    f"{ui.tip('How likely?', 'Chance of rain (%) is the probability that any measurable rain falls during the hour. It says nothing about amount.')} "
                    "A high chance with a tiny bar still means only a sprinkle is expected.</div>",
                    unsafe_allow_html=True)
    else:
        st.markdown(ui.state_panel("🌧", "Rainfall data unavailable",
                                   "The forecast source did not return hourly precipitation for this spot."))

    st.markdown(ui.section("Next five days", "Highs, lows, rain chance and peak gusts"), unsafe_allow_html=True)
    if not daily.empty:
        for i, r in daily.head(5).iterrows():
            day = "Today" if i == 0 else "Tomorrow" if i == 1 else process.label(r["time"], "%A")
            name, ic = process.wx(r.get("weather_code"))
            st.markdown(
                f"<div class='wl-card' style='display:flex;align-items:center;gap:16px;margin:6px 0;padding:11px 16px'>"
                f"<div style='width:104px;font:700 .88rem Sora'>{ui.esc(day)}<div class='sub'>{ui.esc(process.label(r['time'], '%b %d'))}</div></div>"
                f"<div style='font-size:1.6rem'>{ic}</div>"
                f"<div style='flex:1;color:var(--muted);font-size:.82rem'>{ui.esc(name)}</div>"
                f"<div style='font:800 .95rem Sora'>{ui.esc(process.fmt(r['temperature_2m_max'], '°'))} "
                f"<span style='color:var(--dim)'>/ {ui.esc(process.fmt(r['temperature_2m_min'], '°'))}</span></div>"
                f"<div style='width:92px;text-align:right'>{pop_chip(r.get('precipitation_probability_max'))}</div>"
                f"<div style='width:112px;text-align:right;font:700 .78rem \"JetBrains Mono\";color:var(--warn)'>Gust {ui.esc(process.fmt(r.get('wind_gusts_10m_max'), ' mph'))}</div>"
                f"</div>", unsafe_allow_html=True)
    else:
        st.markdown(ui.state_panel("📅", "Daily outlook unavailable"), unsafe_allow_html=True)

# ================================================================== HOURLY TIMELINE
elif page == "Hourly":
    page_header("Hourly Forecast", "Temperature, wind and precipitation, hour by hour.")
    if up.empty:
        st.markdown(ui.state_panel("🕒", "No hourly data available for this location"), unsafe_allow_html=True)
        st.stop()
    span = st.radio("Forecast range", ["Next 24 hours", "Next 48 hours", "Next 72 hours"],
                    horizontal=True, label_visibility="collapsed")
    n = {"Next 24 hours": 24, "Next 48 hours": 48, "Next 72 hours": 72}[span]
    x = up.head(n)

    t1, t2 = st.tabs(["Temperature", "Wind"])
    with t1:
        plot(charts.temp_chart(x, 300), 300)
    with t2:
        plot(charts.wind_chart(x, 300), 300)

    st.markdown(ui.section("Hour detail", "Every value with its unit"), unsafe_allow_html=True)
    rows = []
    for _, r in x.iterrows():
        rows.append([
            process.label(r["time"], "%a %I:%M %p"),
            f"<span style='font-size:1.05rem'>{process.wx(r.get('weather_code'))[1]}</span> {ui.esc(process.wx(r.get('weather_code'))[0])}",
            ui.esc(process.fmt(r.get("temperature_2m"), " °F", 1)),
            ui.esc(process.fmt(r.get("apparent_temperature"), " °F", 1)),
            ui.esc(process.fmt(r.get("wind_speed_10m"), " mph")),
            ui.value_chip(process.direction(r.get("wind_direction_10m")), "var(--accent2)"),
            ui.esc(process.fmt(r.get("wind_gusts_10m"), " mph")),
            pop_chip(r.get("precipitation_probability")),
            ui.esc(process.fmt(r.get("precipitation"), " in", 2)),
            ui.esc(process.fmt(r.get("relative_humidity_2m"), " %")),
        ])
    st.markdown(ui.render_table(
        [{"label": "Time"}, {"label": "Sky", "html": True}, {"label": "Temp", "num": True},
         {"label": "Feels like", "num": True}, {"label": "Wind", "num": True},
         {"label": "Dir", "html": True, "num": True}, {"label": "Gust", "num": True},
         {"label": "Rain chance", "html": True, "num": True}, {"label": "Amount", "num": True},
         {"label": "Humidity", "num": True}],
        rows, 460), unsafe_allow_html=True)

# ================================================================== PRECIPITATION LAB
elif page == "Rain":
    page_header("Rain", "When it rains, how much, and how likely — hour by hour.")
    if up.empty:
        st.markdown(ui.state_panel("🌧", "No hourly precipitation data available"), unsafe_allow_html=True)
        st.stop()

    horizon = st.radio("Look-ahead", ["Next 24 hours", "Next 48 hours", "Next 72 hours"],
                       horizontal=True, label_visibility="collapsed")
    n = {"Next 24 hours": 24, "Next 48 hours": 48, "Next 72 hours": 72}[horizon]
    x = up.head(n).copy()
    for col in ("precipitation", "rain", "snowfall", "precipitation_probability"):
        if col in x:
            x[col] = pd.to_numeric(x[col], errors="coerce")
    win = process.precip_windows(x)
    cum = process.accumulation(x["precipitation"], x["snowfall"])

    st.markdown(ui.section("The short answer"),
                unsafe_allow_html=True)
    if win["measurable"]:
        st.markdown(
            f"<div class='wl-start'><div class='a'>🌧 Wet window: {ui.esc(process.label(win['start'], '%a %I %p'))} → "
            f"{ui.esc(process.label(win['end'], '%a %I %p'))}</div>"
            f"<div class='b'>Heaviest around {ui.esc(process.label(win['peak'], '%a %I %p'))} · "
            f"up to {ui.esc(process.fmt(win['peak_qpf'], ' in', 2))} expected that hour</div></div>", unsafe_allow_html=True)
    elif win["possible_only"]:
        st.markdown(
            f"<div class='wl-start'><div class='a'>☁️ Probably dry — but a sprinkle can't be ruled out</div>"
            f"<div class='b'>Top chance is {ui.esc(process.fmt(win['peak_pop'], '%'))} near "
            f"{ui.esc(process.label(win['peak'], '%a %I %p'))}. The forecast expects no measurable accumulation.</div></div>",
            unsafe_allow_html=True)
    else:
        st.markdown(ui.state_panel("🌤", "No rain expected in this window",
                                   f"Highest hourly chance is {win['max_pop']:.0f}% — comfortably low."),
                    unsafe_allow_html=True)
    kpi_row([
        ("Rainfall total", f"{ui.esc(process.fmt(win['qpf_total'], '', 2))} <small>in</small>", "Expected, entire window"),
        ("Snowfall total", f"{ui.esc(process.fmt(win['snow_total'], '', 2))} <small>in</small>", "Accumulation"),
        ("Top chance", f"{ui.esc(process.fmt(win['max_pop'], '', 0))} <small>%</small>", "Any hour"),
        ("Heaviest hour", ui.esc(process.label(win["peak"], "%a %I %p")) if win["peak"] is not None else "—", "Most rain expected"),
    ])

    st.markdown(ui.section("Hour by hour", "Icon · chance (%) · expected amount (in) · intensity"),
                unsafe_allow_html=True)
    st.markdown(f"<div class='wl-note' style='margin-bottom:10px'>{ui.tip('Chance', 'PoP — the probability that measurable rain falls during the hour.')} "
                f"{ui.tip('Amount', 'QPF — the expected rainfall for the hour, in inches (liquid equivalent).')} "
                f"{ui.tip('Intensity', 'Categories come from the hourly amount: Very light < 0.01 in, Light 0.01–0.04 in, Moderate 0.05–0.11 in, Heavy 0.12–0.24 in, Very heavy ≥ 0.25 in.')} "
                "Chance answers <b>will it rain?</b> — amount answers <b>how much?</b></div>", unsafe_allow_html=True)
    cards = []
    for _, r in x.iterrows():
        q = pd.to_numeric(r.get("precipitation"), errors="coerce")
        q = 0.0 if pd.isna(q) else float(q)
        pop = pd.to_numeric(r.get("precipitation_probability"), errors="coerce")
        pop = float(pop) if pd.notna(pop) else None
        iname, icol, _ = process.intensity(q)
        ptype = process.hourly_type(r.get("rain"), r.get("snowfall"), r.get("weather_code"))
        ic = process.wx(r.get("weather_code"))[1]
        wet = q > process.TRACE
        pop_txt = ui.esc(process.fmt(pop, "%")) if pop is not None else "—"
        bar = f"<div class='wl-prog'><i style='width:{min(100, pop or 0):.0f}%'></i></div>" if pop is not None else ""
        qpf_html = f"{ui.esc(process.fmt(q, ' in', 2))}" if wet else "—"
        type_chip = ui.int_chip(iname, icol) if wet else "<span class='wl-int' style='background:var(--panel3);color:var(--muted)'>Dry</span>"
        cards.append(
            f"<div class='wl-hc'><div class='t'>{ui.esc(process.label(r['time'], '%a %I %p'))}</div>"
            f"<div class='ic'>{ic}</div>"
            f"<div style='font:600 .66rem JetBrains Mono;color:var(--blue)'>Chance {pop_txt}</div>{bar}"
            f"<div style='font:800 1.02rem Sora;margin-top:7px'>{qpf_html}</div>"
            f"<div style='margin:6px 0'>{type_chip}</div>"
            f"<div style='font:500 .6rem JetBrains Mono;color:var(--dim)'>{ui.esc(ptype)}</div></div>")
    st.markdown(f"<div class='wl-strip'>{''.join(cards)}</div>", unsafe_allow_html=True)

    st.markdown(ui.section("The charts"), unsafe_allow_html=True)
    g1, g2 = st.tabs(["How much & how likely", "Rain vs snow & build-up"])
    with g1:
        plot(charts.precip_chart(x, 330), 330)
        st.caption("Bars (left axis) are expected inches. Line (right axis) is chance. Two different questions — two different axes.")
    with g2:
        plot(charts.rain_snow_chart(x, 260), 260)
        plot(charts.accumulation_chart(x, cum, 260), 260)

    transitions = process.snow_rain_transitions(x)
    if transitions:
        st.markdown(ui.section("Snow ↔ rain handoffs", "Where wintry mix is possible"), unsafe_allow_html=True)
        for t, a, b in transitions[:6]:
            st.markdown(f"<div class='wl-start'><div class='a'>🔄 {ui.esc(process.label(t, '%a %I %p'))}: "
                        f"{ui.esc(a)} → {ui.esc(b)}</div>"
                        f"<div class='b'>Flips as temperatures cross freezing.</div></div>", unsafe_allow_html=True)

    with st.expander("Full data table"):
        rows = [[
            process.label(r["time"], "%a %I %p"),
            ui.esc(process.hourly_type(r.get("rain"), r.get("snowfall"), r.get("weather_code"))),
            pop_chip(r.get("precipitation_probability")),
            ui.esc(process.fmt(r.get("precipitation"), " in", 2)),
            ui.esc(process.fmt(r.get("rain"), " in", 2)),
            ui.esc(process.fmt(r.get("snowfall"), " in", 2)),
            ui.esc(process.intensity(r.get("precipitation"))[0]),
            ui.esc(process.fmt(r.get("relative_humidity_2m"), " %")),
        ] for _, r in x.iterrows()]
        st.markdown(ui.render_table(
            [{"label": "Time"}, {"label": "Type"}, {"label": "Chance", "html": True, "num": True},
             {"label": "Amount", "num": True}, {"label": "Rain", "num": True}, {"label": "Snow", "num": True},
             {"label": "Intensity"}, {"label": "Humidity", "num": True}],
            rows, 420), unsafe_allow_html=True)
    st.markdown("<div class='wl-note'>Forecasts arrive hour by hour. For minute-by-minute radar tracking, "
                "open the <b>Radar</b> tab.</div>", unsafe_allow_html=True)

# ================================================================== 10-DAY OUTLOOK
elif page == "10 Day":
    page_header("10-Day Outlook", "Daily highs, lows, rain chances and peak gusts for the week ahead.")
    if daily.empty:
        st.markdown(ui.state_panel("📅", "Daily outlook unavailable"), unsafe_allow_html=True)
        st.stop()
    plot(charts.temp_range_chart(daily, 320), 320)
    plot(charts.daily_gust_chart(daily, 260), 260)
    st.markdown(ui.section("Day cards", "Rain chance (%) · expected amount (in) · peak gust (mph)"), unsafe_allow_html=True)
    cards = []
    for i, r in daily.iterrows():
        day = "Today" if i == 0 else process.label(r["time"], "%a %d")
        name, ic = process.wx(r.get("weather_code"))
        cards.append(
            f"<div class='wl-hc' style='flex:0 0 172px;text-align:left;padding:12px 13px'>"
            f"<div class='t'>{ui.esc(day.upper())}</div>"
            f"<div style='display:flex;align-items:center;gap:9px;margin:8px 0 2px'><div style='font-size:1.7rem'>{ic}</div>"
            f"<div><div style='font:800 1.05rem Sora'>{ui.esc(process.fmt(r['temperature_2m_max'], '°F'))}</div>"
            f"<div style='font:600 .74rem JetBrains Mono;color:var(--blue)'>{ui.esc(process.fmt(r['temperature_2m_min'], '°F'))}</div></div></div>"
            f"<div style='color:var(--muted);font-size:.7rem;min-height:30px'>{ui.esc(name)}</div>"
            f"<div style='margin:5px 0'>{pop_chip(r.get('precipitation_probability_max'))}</div>"
            f"<div style='font:600 .68rem JetBrains Mono;color:var(--snow)'>Amount {ui.esc(process.fmt(r.get('precipitation_sum'), ' in', 2))}</div>"
            f"<div style='font:700 .68rem JetBrains Mono;color:var(--warn);margin-top:3px'>Gust {ui.esc(process.fmt(r.get('wind_gusts_10m_max'), ' mph'))}</div>"
            f"<div style='font:500 .62rem JetBrains Mono;color:var(--dim);margin-top:4px'>☀ {ui.esc(process.label(r.get('sunrise'), '%I:%M'))} · "
            f"🌙 {ui.esc(process.label(r.get('sunset'), '%I:%M'))}</div></div>")
    st.markdown(f"<div class='wl-strip'>{''.join(cards)}</div>", unsafe_allow_html=True)

# ================================================================== WIND INTELLIGENCE
elif page == "Wind":
    page_header("Wind", "Sustained wind, gusts and direction for the coming days.")
    if up.empty:
        st.markdown(ui.state_panel("🍃", "No hourly wind data available"), unsafe_allow_html=True)
        st.stop()
    span = st.radio("Window", ["Next 24 hours", "Next 48 hours", "Next 72 hours"], horizontal=True,
                    label_visibility="collapsed")
    n = {"Next 24 hours": 24, "Next 48 hours": 48, "Next 72 hours": 72}[span]
    x = up.head(n)
    peak = process.peak_hour(x, "wind_gusts_10m")
    kpi_row([
        ("Wind now", f"{ui.esc(process.fmt(current.get('wind_speed_10m')))} <small>mph</small>",
         f"From the {ui.esc(process.direction(current.get('wind_direction_10m')))}"),
        ("Gusts now", f"{ui.esc(process.fmt(current.get('wind_gusts_10m')))} <small>mph</small>", "10 m level"),
        ("Peak gust ahead", f"{ui.esc(process.fmt(peak.get('wind_gusts_10m') if peak is not None else None))} <small>mph</small>",
         "In selected window"),
        ("Peak moment", ui.esc(process.label(peak["time"], "%a %I %p")) if peak is not None else "—",
         f"Direction {ui.esc(process.direction(peak.get('wind_direction_10m'))) if peak is not None else '—'}"),
        ("Average gusts", f"{ui.esc(process.fmt(pd.to_numeric(x.get('wind_gusts_10m'), errors='coerce').mean()))} <small>mph</small>",
         "Across the window"),
    ])

    st.markdown(ui.section("Gust timeline", "Bars: sustained wind. Line: gusts."), unsafe_allow_html=True)
    plot(charts.wind_chart(x, 330), 330)

    st.markdown(ui.section("Daily peak gusts"), unsafe_allow_html=True)
    if not daily.empty:
        plot(charts.daily_gust_chart(daily, 280), 280)

    st.markdown(ui.section("Direction shifts", "When the wind swings 45° or more"), unsafe_allow_html=True)
    shifts = process.direction_shifts(x["time"], x.get("wind_direction_10m"))
    if shifts:
        for s in shifts[:8]:
            st.markdown(f"<div class='wl-start'><div class='a'>🧭 {ui.esc(s['from'])} → {ui.esc(s['to'])} "
                        f"({s['delta']:.0f}° swing) near {ui.esc(process.label(s['time'], '%a %I %p'))}</div>"
                        f"<div class='b'>A turn this sharp often marks a front — and a change in wind strength.</div></div>",
                        unsafe_allow_html=True)
    else:
        st.markdown("<div class='wl-note'>Steady direction — no swings of 45° or more in this window.</div>",
                    unsafe_allow_html=True)

    st.markdown(ui.section("Hour by hour"), unsafe_allow_html=True)
    rows = [[
        process.label(r["time"], "%a %I %p"),
        ui.esc(process.fmt(r.get("wind_speed_10m"), " mph")),
        ui.value_chip(process.direction(r.get("wind_direction_10m")), "var(--accent2)"),
        ui.esc(process.fmt(r.get("wind_gusts_10m"), " mph")),
    ] for _, r in x.iterrows()]
    st.markdown(ui.render_table(
        [{"label": "Time"}, {"label": "Wind", "num": True}, {"label": "Direction", "html": True, "num": True},
         {"label": "Gusts", "num": True}],
        rows, 440), unsafe_allow_html=True)
    st.markdown("<div class='wl-note'>Want to see how the models disagree on gusts? "
                "Open the <b>Models</b> tab.</div>", unsafe_allow_html=True)

# ================================================================== LIVE RADAR
elif page == "Radar":
    page_header("Radar", "National rain, snow and clouds — animated for the past two hours.")
    lat, lon = place["lat"], place["lon"]
    radar = data.fetch_radar_frames()
    opacity = SETTINGS["radar_opacity"] / 100
    speed = {"Slow": 1100, "Normal": 750, "Fast": 420}[SETTINGS["radar_speed"]]

    if radar.get("ok"):
        all_frames = radar["frames"]
        has_sat = any(f["kind"] == "sat" for f in all_frames)
        layer_opts = ["Rain & snow", "Cloud tops"] if has_sat else ["Rain & snow"]
        layer = st.segmented_control("Layer", layer_opts, key="radar_layer")
        SCHEMES = {"Universal Blue": 2, "TITAN": 3, "The Weather Channel": 4, "Meteored": 5,
                   "NEXRAD": 6, "Rainbow": 7, "Dark Sky": 8, "Original": 1}
        scheme_name = st.selectbox("Color scheme", list(SCHEMES), index=0, key="radar_scheme")
        SCHEME = SCHEMES[scheme_name]
        kinds = ("sat",) if layer == "Cloud tops" else ("past", "nowcast")
        frames = [f for f in all_frames if f["kind"] in kinds]  # chronological
        labels = []
        for f in frames:
            t_local = (datetime.fromtimestamp(f["time"], tz=timezone.utc) + pd.Timedelta(seconds=utc_off))
            tag = {"nowcast": "Forecast", "sat": "Clouds"}.get(f["kind"], "Radar")
            labels.append(f"{tag} · {t_local.strftime('%I:%M %p').lstrip('0')}")
        frames_js = json.dumps([f["path"] for f in frames])
        labels_js = json.dumps(labels)
        start_idx = len([f for f in frames if f["kind"] != "sat"]) - 1 if any(f["kind"] != "sat" for f in frames) else len(frames) - 1  # newest completed scan
        st.markdown(
            f"<div class='wl-note' style='margin-bottom:10px'>Newest scan: <b>{ui.esc(labels[start_idx])}</b> · "
            "updates every ~10 minutes. Use Play to replay the last two hours.</div>",
            unsafe_allow_html=True)
        radar_html = f"""
    <style>
      @media(max-width:640px){{ #wl-map{{height:400px}} #wl-frame{{font-size:.58rem;padding:5px 10px}} }}
    </style>
    <div style="position:relative">
      <div id="wl-map" style="height:640px;border:1px solid var(--line2);border-radius:18px;overflow:hidden"></div>
      <div id="wl-frame" class="wl-obs">RADAR · loading…</div>
      <div id="wl-warn" style="display:none;position:absolute;left:50%;bottom:16px;transform:translateX(-50%);z-index:800;
           background:rgba(60,20,26,.92);border:1px solid rgba(255,93,110,.5);border-radius:10px;padding:8px 14px;
           color:#ffc9cf;font:500 .72rem 'JetBrains Mono'">Radar tiles are loading slowly — the upstream service may be busy.</div>
    </div>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script>
    const LAT={lat!r}, LON={lon!r}, NAME={json.dumps(place["name"])};
    const FRAMES={frames_js}, LABELS={labels_js}, START={max(start_idx, 0)};
    const OPACITY={opacity!r}, SPEED={speed}, SCHEME={SCHEME}, LAYER={json.dumps(layer)};
    const map = L.map('wl-map', {{zoomControl:true}}).setView([LAT,LON], 7);
    const base = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}',
      {{maxZoom:16, attribution:'Basemap © Esri · Radar & clouds © RainViewer'}}).addTo(map);
    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{{z}}/{{y}}/{{x}}',
      {{maxZoom:16, opacity:.85, pane:'tilePane', zIndex:450}}).addTo(map);
    let layers = [], errors = 0, current = START, timer = null;
    FRAMES.forEach((p, i) => {{
      const url = LAYER === 'Cloud tops'
        ? 'https://tilecache.rainviewer.com' + p + '/color/' + SCHEME + '/0/256_{{z}}_{{x}}_{{y}}.jpg'
        : 'https://tilecache.rainviewer.com' + p + '/256/{{z}}/{{x}}/{{y}}/' + SCHEME + '/1_1.png';
      const l = L.tileLayer(url,
        {{maxZoom:16, opacity: 0, zIndex: 300 + i}});
      l.on('tileerror', () => {{ errors++; if (errors > 10) document.getElementById('wl-warn').style.display='block'; }});
      layers.push(l);
    }});
    const marker = L.circleMarker([LAT,LON], {{radius:7,color:'#45d6e8',fillColor:'#45d6e8',fillOpacity:.9,weight:2}})
      .addTo(map).bindPopup(NAME);
    function show(i) {{
      current = i;
      layers.forEach((l, j) => {{ if (j === i) {{ l.setOpacity(OPACITY); if (!map.hasLayer(l)) l.addTo(map); }} else l.setOpacity(0); }});
      document.getElementById('wl-frame').textContent = LABELS[i].toUpperCase();
    }}
    function step() {{ show((current + 1) % FRAMES.length); }}
    const btn = document.createElement('button');
    btn.textContent = '▶ Play';
    btn.style.cssText = 'position:absolute;right:14px;top:14px;z-index:900;border:1px solid var(--line2);background:var(--panel);color:var(--text);font:600 .74rem Inter;padding:7px 13px;border-radius:9px;cursor:pointer';
    btn.onclick = () => {{
      if (timer) {{ clearInterval(timer); timer = null; btn.textContent = '▶ Play'; }}
      else {{ timer = setInterval(step, SPEED); btn.textContent = '⏸ Pause'; }}
    }};
    document.querySelector('div[style*="position:relative"]').appendChild(btn);
    show(START);
    </script>"""
        components.html(radar_html, height=665, scrolling=False)
        st.caption("Radar & satellite imagery © RainViewer, aggregated from national weather services. "
                   "Radar renders rain and snow with their own timestamps above the map; "
                   "cloud tops are satellite infrared when RainViewer publishes frames.")
    else:
        # fallback: Iowa Environmental Mesonet NEXRAD mosaic (also keyless)
        st.info(f"Radar frame service is unavailable right now ({radar.get('reason','')}). "
                "Showing the NEXRAD backup layer — the latest national mosaic.")
        radar_html = f"""
    <style>
      @media(max-width:640px){{ #wl-map{{height:400px}} }}
    </style>
    <div style="position:relative">
      <div id="wl-map" style="height:640px;border:1px solid #27394f;border-radius:18px;overflow:hidden"></div>
      <div id="wl-frame" style="position:absolute;left:50%;top:14px;transform:translateX(-50%);z-index:800;background:rgba(8,13,22,.88);border:1px solid #27394f;border-radius:99px;padding:6px 14px;font:500 .64rem 'JetBrains Mono';color:#c6d6e4">NEXRAD · LATEST MOSAIC</div>
    </div>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script>
    const map = L.map('wl-map', {{zoomControl:true}}).setView([{lat!r},{lon!r}], 7);
    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}',
      {{maxZoom:16, attribution:'Basemap © Esri · Radar: NEXRAD mosaic via Iowa Environmental Mesonet'}}).addTo(map);
    L.tileLayer('https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/nexrad-n0q-900913/{{z}}/{{x}}/{{y}}.png',
      {{maxZoom:12, opacity:.7}}).addTo(map);
    L.circleMarker([{lat!r},{lon!r}], {{radius:7,color:'#45d6e8',fillColor:'#45d6e8',fillOpacity:.9,weight:2}}).addTo(map);
    </script>"""
        components.html(radar_html, height=665, scrolling=False)

    st.markdown(ui.section("Active alerts for this spot", "National Weather Service"), unsafe_allow_html=True)
    alerts_panel()

# ================================================================== MODEL DESK
elif page == "Models":
    page_header("Models", "Compare today's leading forecast models, side by side.")

    REGISTRY = [
        {"key": "HRRR", "om": "gfs_hrrr", "desc": "NOAA High-Resolution Rapid Refresh · sharp detail, United States"},
        {"key": "GFS", "om": "gfs_global", "desc": "NOAA Global Forecast System · the classic American global model"},
        {"key": "ECMWF", "om": "ecmwf_ifs025", "desc": "European Centre IFS · the world benchmark global model"},
        {"key": "NBM", "om": "ncep_nbm_conus", "desc": "National Blend of Models · statistically tuned for the US"},
        {"key": "RRFS", "om": None, "desc": "NOAA Rapid Refresh Forecast System · public hourly feed not yet available"},
    ]
    results: dict[str, dict] = {}
    for m in REGISTRY:
        if m["om"] is None:
            results[m["key"]] = {"ok": False, "reason": "Feed not connected yet", "status": "off"}
            continue
        res = data.fetch_model_forecast(place["lat"], place["lon"], place["timezone"], m["om"])
        if res.get("ok"):
            pre = data.prepare(res["data"])
            results[m["key"]] = {"ok": True, "status": "live", "df": pre["hourly"], "now": pre["now"]}
            try:
                mnow = pre["now"]
                mup = data.upcoming(pre["hourly"], mnow)
                mpts = []
                for _, r in mup.head(24).iterrows():
                    if pd.isna(r["time"]):
                        continue
                    mpts.append({
                        "saved_at_utc": datetime.now(timezone.utc).isoformat(),
                        "valid_time_utc": (pd.Timestamp(r["time"]) - pd.Timedelta(seconds=utc_off)).tz_localize("UTC").isoformat(),
                        "lead_hours": (r["time"] - mnow).total_seconds() / 3600,
                        "forecast_temp_f": r.get("temperature_2m"),
                        "forecast_gust_mph": r.get("wind_gusts_10m"),
                        "forecast_wind_mph": r.get("wind_speed_10m"),
                        "forecast_precip_in": r.get("precipitation"),
                        "forecast_rain_in": r.get("rain"),
                        "forecast_snow_in": r.get("snowfall"),
                        "forecast_pop_pct": r.get("precipitation_probability"),
                    })
                archive.save_forecast_runs(m["key"], place["name"], place["lat"], place["lon"], mpts)
            except sqlite3.Error:
                pass
        else:
            results[m["key"]] = {"ok": False, "reason": res.get("reason", "Unknown failure"), "status": "bad"}

    st.markdown(ui.section("Model availability"), unsafe_allow_html=True)
    for m in REGISTRY:
        r = results[m["key"]]
        if r["status"] == "live":
            pill = ui.status_pill("● Available", "ok")
        elif r["status"] == "bad":
            pill = ui.status_pill("● Unavailable right now", "bad")
        else:
            pill = ui.status_pill("● Coming soon", "off")
        reason = f"<div class='mdesc' style='color:var(--red)'>{ui.esc(r.get('reason'))}</div>" if r["status"] == "bad" else ""
        st.markdown(f"<div class='wl-modelrow'><div class='mid'>{ui.esc(m['key'])}</div>"
                    f"<div class='mdesc'>{ui.esc(m['desc'])}</div>{reason}{pill}</div>", unsafe_allow_html=True)

    live = {k: v for k, v in results.items() if v["ok"]}
    n_live = len(live)
    if not live:
        st.markdown(ui.state_panel("🧮", "No model data could be retrieved",
                                   "Every request failed — WINDLINE never invents values. Try again shortly."),
                    unsafe_allow_html=True)
        st.stop()

    win_dfs: dict[str, pd.DataFrame] = {}
    for k, v in live.items():
        df = v["df"]
        if df.empty:
            continue
        idx0 = 0
        if v.get("now") is not None:
            after = df[df["time"] >= v["now"].floor("h")]
            idx0 = df.index.get_loc(after.index[0]) if not after.empty else 0
        win_dfs[k] = df.iloc[idx0: idx0 + 24].reset_index(drop=True)

    st.markdown(ui.section("Model comparison", f"{n_live} models · next 24 hours"), unsafe_allow_html=True)
    var = st.radio("Compare", [("Gusts (mph)", "wind_gusts_10m", "mph"), ("Wind (mph)", "wind_speed_10m", "mph"),
                               ("Temperature (°F)", "temperature_2m", "°F"), ("Rainfall (in)", "precipitation", "in"),
                               ("Rain chance (%)", "precipitation_probability", "%")],
                   format_func=lambda t: t[0], horizontal=True, label_visibility="collapsed")
    col, unit = var[1], var[2]

    plot(charts.model_compare_chart(win_dfs, col, unit, 350), 350)
    plot(charts.model_spread_chart(win_dfs, col, unit, 270), 270)
    st.markdown(f"<div class='wl-note'>{ui.tip('Reading the band', 'The shaded band stretches from the lowest to the highest model value. A wide band means the models disagree — and confidence in the forecast is lower.')} "
                "</div>", unsafe_allow_html=True)

    st.markdown(ui.section("Peak timing", "When each model expects its maximum in the next 24 h"), unsafe_allow_html=True)
    rows = []
    for k, df in win_dfs.items():
        if df.empty or col not in df or pd.to_numeric(df[col], errors="coerce").notna().sum() == 0:
            continue
        peak = df.loc[pd.to_numeric(df[col], errors="coerce").idxmax()]
        rows.append([k, ui.esc(process.fmt(peak[col], f" {unit}", 2)),
                     ui.esc(process.label(peak["time"], "%a %I %p"))])
    if rows:
        st.markdown(ui.render_table(
            [{"label": "Model"}, {"label": f"Peak value", "num": True}, {"label": "Expected at", "num": True}],
            rows, 260), unsafe_allow_html=True)
    else:
        st.markdown(ui.state_panel("🧮", "No model reported this variable in the window"), unsafe_allow_html=True)

    st.markdown(ui.section("Accuracy history", "Every model run is archived automatically"), unsafe_allow_html=True)
    stats = archive.run_stats()
    if stats.empty:
        st.markdown(ui.state_panel("🗄", "History is building",
                                   "Every visit adds to it. Accuracy scoring switches on once enough history exists."),
                    unsafe_allow_html=True)
    else:
        stats["first_run"] = pd.to_datetime(stats["first_run"], utc=True).dt.strftime("%b %d, %H:%M")
        stats["last_run"] = pd.to_datetime(stats["last_run"], utc=True).dt.strftime("%b %d, %H:%M")
        rows = [[ui.esc(r["model"]), f"{int(r['archived_points']):,}",
                 ui.esc(r["first_run"]), ui.esc(r["last_run"]), f"{int(r['verified_points']):,}"]
                for _, r in stats.iterrows()]
        st.markdown(ui.render_table(
            [{"label": "Model"}, {"label": "Stored points", "num": True}, {"label": "First run"},
             {"label": "Latest run"}, {"label": "Verified", "num": True}],
            rows, 260), unsafe_allow_html=True)

# ================================================================== HISTORY
elif page == "History":
    page_header("History", "What WINDLINE forecast in the past, and how it compares with reality.")

    tab_runs, tab_snap = st.tabs(["Forecast log", "Visit snapshots"])

    with tab_runs:
        runs = archive.load_runs(limit=4000)
        if runs.empty:
            st.markdown(ui.state_panel("🗄", "Nothing logged yet",
                                       "Records build up automatically as you use WINDLINE."),
                        unsafe_allow_html=True)
        else:
            locations = ["All locations"] + sorted(runs["location"].unique().tolist())
            loc = st.selectbox("Location", locations, label_visibility="collapsed")
            view = runs if loc == "All locations" else runs[runs["location"] == loc]
            kpi_row([
                ("Logged points", f"{len(view):,}", "Hourly forecast values"),
                ("Sources", str(view["model"].nunique()), "Models + primary feed"),
                ("Observations", f"{int(view['observed_at_utc'].notna().sum()):,}", "Landing soon"),
            ])
            view = view.copy()
            view["saved_at_utc"] = pd.to_datetime(view["saved_at_utc"], utc=True).dt.strftime("%b %d %H:%M")
            view["valid_time_utc"] = pd.to_datetime(view["valid_time_utc"], utc=True).dt.strftime("%b %d %H:%M")
            view["lead_hours"] = pd.to_numeric(view["lead_hours"], errors="coerce").round(0)
            rows = [[
                ui.esc(r["model"]), ui.esc(r["location"]),
                ui.esc(r["saved_at_utc"]), ui.esc(r["valid_time_utc"]),
                ui.esc(process.fmt(r["lead_hours"], " h")),
                ui.esc(process.fmt(r["forecast_temp_f"], " °F", 1)),
                ui.esc(process.fmt(r["forecast_gust_mph"], " mph")),
                ui.esc(process.fmt(r["forecast_wind_mph"], " mph")),
                ui.esc(process.fmt(r["forecast_precip_in"], " in", 2)),
                pop_chip(r["forecast_pop_pct"]),
            ] for _, r in view.head(300).iterrows()]
            st.markdown(ui.render_table(
                [{"label": "Source"}, {"label": "Location"}, {"label": "Logged (UTC)"},
                 {"label": "Valid (UTC)"}, {"label": "Lead", "num": True}, {"label": "Temp", "num": True},
                 {"label": "Gusts", "num": True}, {"label": "Wind", "num": True},
                 {"label": "Rain", "num": True}, {"label": "Chance", "html": True, "num": True}],
                rows, 400), unsafe_allow_html=True)
            csv = archive.export_runs_csv()
            if csv:
                st.download_button("⤓ Export everything (CSV)", csv, "windline_forecast_log.csv", "text/csv")
            st.markdown("<div class='wl-note'>Stored forecasts become the baseline for accuracy "
                        "scoring. Once observations flow in, WINDLINE can measure each source "
                        "against reality and weight them by performance.</div>", unsafe_allow_html=True)

    with tab_snap:
        try:
            with archive.connect() as con:
                hist = pd.read_sql_query(
                    "SELECT * FROM snapshots WHERE location=? ORDER BY saved_at DESC LIMIT 500",
                    con, params=(place["name"],))
        except sqlite3.Error:
            hist = pd.DataFrame(columns=archive.SNAPSHOT_COLUMNS)
        if hist.empty:
            st.markdown(ui.state_panel("🗄", "No snapshots for this location yet",
                                       "They build up automatically as you browse WINDLINE."),
                        unsafe_allow_html=True)
        else:
            st.markdown(f"<div class='wl-card'><div class='lab'>Snapshots · {ui.esc(place['name'])}</div>"
                        f"<div class='val'>{len(hist)}</div></div>", unsafe_allow_html=True)
            plot(charts.archive_gust_chart(hist, 280), 280)
            view = hist.copy()
            view["saved_at"] = pd.to_datetime(view["saved_at"], errors="coerce", utc=True).dt.strftime("%b %d %H:%M")
            rows = [[
                ui.esc(r["saved_at"]),
                ui.esc(process.fmt(r["temp"], " °F", 1)),
                ui.esc(process.fmt(r["gust_mph"], " mph")),
                ui.esc(process.fmt(r["wind_mph"], " mph")),
                ui.esc(process.fmt(r["precip_in"], " in", 2)),
                pop_chip(r["rain_probability"]),
            ] for _, r in view.iterrows()]
            st.markdown(ui.render_table(
                [{"label": "Logged (UTC)"}, {"label": "Temp", "num": True}, {"label": "Gusts", "num": True},
                 {"label": "Wind", "num": True}, {"label": "Rain", "num": True}, {"label": "Chance", "html": True, "num": True}],
                rows, 380), unsafe_allow_html=True)

# ================================================================== ABOUT
else:
    page_header("About WINDLINE", "Where the data comes from and how to read it.")

    cards = [
        ("Forecast", "Open-Meteo",
         "Current conditions, hourly and 10-day fields, in °F, mph and inches. Refreshed from the "
         "upstream service every 10 minutes. open-meteo.com"),
        ("Alerts", "National Weather Service",
         "Active alert products for your exact spot, pulled from api.weather.gov every 5 minutes. "
         "WINDLINE shows them clearly but never replaces official NWS statements."),
        ("Radar", "RainViewer + NEXRAD",
         "Smoothed radar frames with real timestamps, replayable over the past two hours. A NEXRAD "
         "national mosaic from the Iowa Environmental Mesonet serves as backup."),
        ("Models", "HRRR · GFS · ECMWF · NBM",
         "Each model is fetched individually so results can be compared directly. RRFS joins when a "
         "public feed becomes available."),
        ("Memory", "Local history on this device",
         "WINDLINE stores its forecasts in a local database. Over time that history supports "
         "accuracy scoring and source weighting."),
        ("Guidance, not gospel", "Always heed official warnings",
         "WINDLINE is an independent dashboard. For watches, warnings and advisories, follow your "
         "local National Weather Service office."),
    ]
    for title, src, body in cards:
        st.markdown(f"<div class='wl-card' style='margin:8px 0'><div class='lab'>{ui.esc(title)}</div>"
                    f"<div style='font:700 .95rem Sora;margin-top:5px'>{ui.esc(src)}</div>"
                    f"<div class='sub' style='margin-top:6px;font-size:.78rem;line-height:1.55'>{ui.esc(body)}</div></div>",
                    unsafe_allow_html=True)

    st.markdown(ui.section("Plain-language glossary"), unsafe_allow_html=True)
    gl = [("PoP / Chance (%)", "The probability that measurable precipitation (≥ 0.01 in) falls during the hour."),
          ("QPF / Amount (in)", "The expected amount of liquid precipitation for the hour, in inches."),
          ("Gust (mph)", "A short burst of wind — the peak you'd feel over seconds, not the average."),
          ("Lead time", "How far ahead a forecast value applies (e.g. an 18-hour lead means it's for 18 hours from the model run)."),
          ("Model spread", "The range between models for the same hour. Wider = less certain.")]
    for term, body in gl:
        st.markdown(f"<div class='wl-start'><div class='a'>{ui.esc(term)}</div><div class='b'>{ui.esc(body)}</div></div>",
                    unsafe_allow_html=True)

st.markdown("<div class='wl-foot'>Forecast guidance is not an official warning — "
            "always follow your local National Weather Service office for watches, warnings and advisories.</div>",
            unsafe_allow_html=True)
