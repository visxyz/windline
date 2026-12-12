"""WINDLINE data layer.

External sources (all documented, keyless, public):
  - Open-Meteo forecast + geocoding: https://open-meteo.com/en/docs
  - Open-Meteo per-model runs via the ``models`` parameter (HRRR, GFS, ECMWF IFS, NBM).
  - National Weather Service active alerts: https://www.weather.gov/documentation/services-web-api
Units are requested as US customary: Fahrenheit, mph, inches.
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
import requests
import time

API = "https://api.open-meteo.com/v1/forecast"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
NWS_ALERTS = "https://api.weather.gov/alerts/active"
UA = {"User-Agent": "WINDLINE/1.0 (personal weather app)"}

# US state names and abbreviations, used to normalize searches like "clifton nj".
US_STATES = {
    "al": "Alabama", "ak": "Alaska", "az": "Arizona", "ar": "Arkansas", "ca": "California",
    "co": "Colorado", "ct": "Connecticut", "de": "Delaware", "dc": "District of Columbia",
    "fl": "Florida", "ga": "Georgia", "hi": "Hawaii", "id": "Idaho", "il": "Illinois",
    "in": "Indiana", "ia": "Iowa", "ks": "Kansas", "ky": "Kentucky", "la": "Louisiana",
    "me": "Maine", "md": "Maryland", "ma": "Massachusetts", "mi": "Michigan", "mn": "Minnesota",
    "ms": "Mississippi", "mo": "Missouri", "mt": "Montana", "ne": "Nebraska", "nv": "Nevada",
    "nh": "New Hampshire", "nj": "New Jersey", "nm": "New Mexico", "ny": "New York",
    "nc": "North Carolina", "nd": "North Dakota", "oh": "Ohio", "ok": "Oklahoma", "or": "Oregon",
    "pa": "Pennsylvania", "ri": "Rhode Island", "sc": "South Carolina", "sd": "South Dakota",
    "tn": "Tennessee", "tx": "Texas", "ut": "Utah", "vt": "Vermont", "va": "Virginia",
    "wa": "Washington", "wv": "West Virginia", "wi": "Wisconsin", "wy": "Wyoming",
    "pr": "Puerto Rico", "vi": "U.S. Virgin Islands", "gu": "Guam",
}
US_STATES_INV = {s.lower(): s for s in US_STATES.values()}

CURRENT_VARS = (
    "temperature_2m,relative_humidity_2m,dew_point_2m,apparent_temperature,is_day,precipitation,"
    "rain,showers,snowfall,weather_code,cloud_cover,pressure_msl,surface_pressure,"
    "visibility,wind_speed_10m,wind_direction_10m,wind_gusts_10m"
)
HOURLY_VARS = (
    "temperature_2m,relative_humidity_2m,dew_point_2m,apparent_temperature,"
    "precipitation_probability,precipitation,rain,showers,snowfall,snow_depth,weather_code,"
    "cloud_cover,visibility,wind_speed_10m,wind_direction_10m,wind_gusts_10m,uv_index,pressure_msl"
)
DAILY_VARS = (
    "weather_code,temperature_2m_max,temperature_2m_min,apparent_temperature_max,apparent_temperature_min,"
    "sunrise,sunset,daylight_duration,sunshine_duration,uv_index_max,precipitation_sum,rain_sum,"
    "snowfall_sum,precipitation_hours,precipitation_probability_max,wind_speed_10m_max,"
    "wind_gusts_10m_max,wind_direction_10m_dominant"
)


# ------------------------------------------------------------------ geocoding
def _geocode_call(query: str) -> list[dict]:
    query = (query or "").strip()
    if not query:
        return []
    res = requests.get(GEOCODE, params={"name": query, "count": 10, "language": "en", "format": "json"}, timeout=15)
    res.raise_for_status()
    hits = res.json().get("results", []) or []
    out = []
    for h in hits:
        name = ", ".join(str(v) for v in [h.get("name"), h.get("admin1"), h.get("country_code")] if v)
        out.append({"name": name, "label": name, "lat": float(h["latitude"]), "lon": float(h["longitude"]),
                    "timezone": h.get("timezone") or "auto", "elev": h.get("elevation"),
                    "us": h.get("country_code") == "US", "pop": h.get("population") or 0})
    return out


@st.cache_data(ttl=900, show_spinner=False)
def geocode(query: str) -> list[dict]:
    """Location search that tolerates loose phrasing like 'clifton nj'.

    Tries several normalizations of the query and merges results, then ranks
    US matches first and by population.
    """
    query = (query or "").strip()
    if not query:
        return []

    # states the user explicitly named, so 'clifton maine' ranks Clifton ME first
    toks = query.replace(",", " ").split()
    full_states = {s.lower() for s in US_STATES.values()}
    wanted_states: set[str] = set()
    for n in (3, 2, 1):
        if len(toks) > n:
            tail = " ".join(w.lower().rstrip(".") for w in toks[-n:])
            state = US_STATES_INV.get(tail)
            if state:
                wanted_states.add(state)

    variants: list[str] = [query]
    toks = query.replace(",", " ").split()
    full_states = {s.lower() for s in US_STATES.values()}
    for n in (2, 1):                                # try 2-word state tails first: 'new jersey'
        if len(toks) > n:
            tail = " ".join(w.lower().rstrip(".") for w in toks[-n:])
            head = " ".join(toks[:-n])
            state = US_STATES.get(tail) or (US_STATES_INV[tail] if tail in full_states else None)
            if state:
                variants.append(f"{head}, {state}")
                variants.append(head)               # bare name as a last resort
                break
    if "," in query:
        parts = [p.strip() for p in query.split(",") if p.strip()]
        if len(parts) == 2:
            tail = parts[1].lower().rstrip(".")
            state = US_STATES.get(tail) or (US_STATES_INV[tail] if tail in full_states else None)
            if state:
                variants.append(f"{parts[0]}, {state}")

    seen: dict[tuple, dict] = {}
    for v in dict.fromkeys(variants):               # dedupe, keep order
        try:
            for hit in _geocode_call(v):
                key = (round(hit["lat"], 2), round(hit["lon"], 2), hit["name"])
                if key not in seen:
                    seen[key] = hit
        except Exception:
            continue
        hits = list(seen.values())
        if len(hits) >= 5:
            break

    hits = list(seen.values())
    # hits in a state the user named come first, then US by population
    named = [h for h in hits if h["us"] and any(s in h["name"] for s in wanted_states)]
    us = [h for h in hits if h["us"] and h not in named]
    others = [h for h in hits if not h["us"]]
    named.sort(key=lambda h: h["pop"], reverse=True)
    us.sort(key=lambda h: h["pop"], reverse=True)
    ranked = (named + us + others)[:8]
    for h in ranked:
        h.pop("us", None)
        h.pop("pop", None)
    return ranked


def parse_coords(query: str) -> dict | None:
    """Accept 'lat, lon' text and return a place dict, or None if not coordinate input."""
    query = (query or "").strip()
    if "," not in query:
        return None
    parts = query.split(",")
    if len(parts) != 2:
        return None
    try:
        lat, lon = float(parts[0]), float(parts[1])
    except ValueError:
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return {"name": f"Pinned location ({lat:.3f}, {lon:.3f})", "label": query, "lat": lat, "lon": lon, "timezone": "auto"}


def resolve_location(query: str) -> tuple[list[dict], str]:
    """Resolve a search query to candidate places. Returns (candidates, error)."""
    coords = parse_coords(query)
    if coords:
        return [coords], ""
    try:
        hits = geocode(query)
    except Exception as ex:  # network / rate-limit / timeout
        return [], f"Location search failed: {ex}"
    if not hits:
        return [], "No match found. Try 'City, State' or a ZIP code."
    return hits, ""


# ------------------------------------------------------------------ forecasts
def _forecast_params(lat: float, lon: float, tz: str, model: str | None = None) -> dict:
    params = {
        "latitude": lat, "longitude": lon, "timezone": tz or "auto",
        "wind_speed_unit": "mph", "temperature_unit": "fahrenheit", "precipitation_unit": "inch",
        "current": CURRENT_VARS, "hourly": HOURLY_VARS, "daily": DAILY_VARS,
        "forecast_days": 10,
    }
    if model:
        params["models"] = model
        params.pop("current", None)          # per-model runs: hourly + daily only
        params["forecast_days"] = 2 if model in ("gfs_hrrr",) else 3
    return params


def _get_json(params: dict, timeout: int = 30, retries: int = 3) -> dict:
    """GET with short retries so one hiccup doesn't fail the request."""
    last: Exception = RuntimeError("unreachable")
    for attempt in range(retries):
        try:
            res = requests.get(API, params=params, timeout=timeout)
            if res.status_code in (502, 503, 504) and attempt < retries - 1:
                time.sleep(1.2 * (attempt + 1))  # upstream blip — try again
                continue
            res.raise_for_status()
            return res.json()
        except (requests.Timeout, requests.ConnectionError) as ex:
            last = ex
            if attempt < retries - 1:
                time.sleep(1.2 * (attempt + 1))
    raise last


@st.cache_data(ttl=600, show_spinner=False)
def fetch_forecast(lat: float, lon: float, tz: str) -> dict:
    """Primary forecast feed (Open-Meteo best-match blend). Returns raw JSON.

    The response is shape-checked before caching: a degenerate 200 (rate-limit
    notice, empty body, partial outage) must never enter the cache, or every
    visitor would crash on it until the TTL expires.
    """
    data = _get_json(_forecast_params(lat, lon, tz))
    hourly = (data or {}).get("hourly") or {}
    if not hourly.get("time") and not (data or {}).get("current"):
        raise ValueError("Forecast service returned an unusable response (no hourly or current data).")
    return data


@st.cache_data(ttl=1200, show_spinner=False)
def fetch_model_forecast(lat: float, lon: float, tz: str, model_id: str) -> dict:
    """Fetch one real model run. Never fabricates values on failure.

    Returns {"ok": True, "data": <json>} or {"ok": False, "reason": <human message>}.
    """
    try:
        data = _get_json(_forecast_params(lat, lon, tz, model_id))
        hourly = (data or {}).get("hourly") or {}
        if not hourly.get("time"):
            return {"ok": False, "reason": "Missing data — the model returned no hourly grid for this point."}
        return {"ok": True, "data": data}
    except requests.Timeout:
        return {"ok": False, "reason": "Failed request — the upstream model service timed out."}
    except requests.HTTPError as ex:
        detail = ""
        try:
            detail = ex.response.json().get("reason", "")
        except Exception:
            pass
        return {"ok": False, "reason": f"Failed request — model service returned an error. {detail}".strip()}
    except Exception as ex:
        return {"ok": False, "reason": f"Failed request — {ex}"}


# ------------------------------------------------------------------ radar
@st.cache_data(ttl=120, show_spinner=False)
def fetch_radar_frames() -> dict:
    """RainViewer public radar index: real, timestamped past frames (and nowcast
    frames when published). Keyless; the smoothing also removes most clutter
    artifacts that raw mosaic products show. Returns a dict ready for the map.
    """
    try:
        res = requests.get("https://api.rainviewer.com/public/weather-maps.json", timeout=15)
        res.raise_for_status()
        j = res.json()
        frames = []
        for kind, group in (("past", (j.get("radar") or {}).get("past") or []),
                            ("nowcast", (j.get("radar") or {}).get("nowcast") or []),
                            ("sat", (j.get("satellite") or {}).get("infrared") or [])):
            for f in group:
                frames.append({"time": int(f["time"]), "path": f["path"], "kind": kind})
        return {"ok": True, "host": j.get("host") or "https://tilecache.rainviewer.com",
                "frames": frames}
    except Exception as ex:
        return {"ok": False, "reason": str(ex)}


# ------------------------------------------------------------------ NWS alerts
@st.cache_data(ttl=300, show_spinner=False)
def fetch_alerts(lat: float, lon: float) -> dict:
    """Active National Weather Service alerts for a point. Keyless public API."""
    try:
        res = requests.get(NWS_ALERTS, params={"point": f"{lat:.4f},{lon:.4f}"},
                           headers=UA, timeout=20)
        res.raise_for_status()
        out = []
        for f in res.json().get("features", []):
            p = f.get("properties", {}) or {}
            out.append({
                "event": p.get("event") or "Weather alert",
                "severity": p.get("severity") or "Unknown",
                "headline": p.get("headline") or "",
                "description": p.get("description") or "",
                "instruction": p.get("instruction") or "",
                "effective": p.get("effective") or "",
                "expires": p.get("expires") or "",
                "senderName": p.get("senderName") or "NWS",
                "link": p.get("@id") or "",
            })
        return {"ok": True, "alerts": out}
    except Exception as ex:
        return {"ok": False, "reason": f"Alert service unavailable: {ex}"}


# ------------------------------------------------------------------ shaping
def prepare(data: dict) -> dict:
    """Turn raw forecast JSON into tidy DataFrames and an 'now' anchor in local place time."""
    current = (data or {}).get("current") or {}
    hourly = pd.DataFrame((data or {}).get("hourly") or {})
    daily = pd.DataFrame((data or {}).get("daily") or {})
    if not hourly.empty and "time" in hourly:
        hourly["time"] = pd.to_datetime(hourly["time"], errors="coerce")
        hourly = hourly.dropna(subset=["time"]).sort_values("time").reset_index(drop=True)
    if not daily.empty and "time" in daily:
        daily["time"] = pd.to_datetime(daily["time"], errors="coerce")
        daily = daily.dropna(subset=["time"]).sort_values("time").reset_index(drop=True)
    now = None
    if current.get("time"):
        now = pd.Timestamp(current["time"])
    elif not hourly.empty:
        now = hourly["time"].iloc[0]
    return {"current": current, "hourly": hourly, "daily": daily, "now": now}


def upcoming(hourly: pd.DataFrame, now: pd.Timestamp | None) -> pd.DataFrame:
    """Hours at or after the current local hour at the forecast location."""
    if hourly.empty or now is None:
        return hourly.iloc[0:0]
    return hourly[hourly["time"] >= now.floor("h")].reset_index(drop=True)
