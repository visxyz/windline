"""WINDLINE meteorological processing.

All categories/timings are derived strictly from the hourly Open-Meteo fields.
Nothing is invented when the source lacks data — functions return explicit
"unknown" markers instead.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

WMO = {
    0: ("Clear", "☀️"), 1: ("Mostly clear", "🌤️"), 2: ("Partly cloudy", "⛅"), 3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"), 48: ("Freezing fog", "🌫️"),
    51: ("Light drizzle", "🌦️"), 53: ("Drizzle", "🌦️"), 55: ("Dense drizzle", "🌧️"),
    56: ("Freezing drizzle", "🌧️"), 57: ("Heavy freezing drizzle", "🌧️"),
    61: ("Light rain", "🌦️"), 63: ("Rain", "🌧️"), 65: ("Heavy rain", "🌧️"),
    66: ("Freezing rain", "🌧️"), 67: ("Heavy freezing rain", "🌧️"),
    71: ("Light snow", "🌨️"), 73: ("Snow", "❄️"), 75: ("Heavy snow", "❄️"), 77: ("Snow grains", "🌨️"),
    80: ("Light showers", "🌦️"), 81: ("Rain showers", "🌧️"), 82: ("Violent showers", "🌧️"),
    85: ("Snow showers", "🌨️"), 86: ("Heavy snow showers", "❄️"),
    95: ("Thunderstorms", "⛈️"), 96: ("Thunderstorms, hail", "⛈️"), 99: ("Severe t-storms, hail", "⛈️"),
}

COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def wx(code) -> tuple[str, str]:
    try:
        return WMO.get(int(code), ("Conditions", "🌤️"))
    except (TypeError, ValueError):
        return ("Conditions", "🌤️")


def direction(deg) -> str:
    try:
        deg = float(deg)
        if math.isnan(deg):
            return "—"
        return COMPASS[int((deg % 360) / 22.5 + 0.5) % 16]
    except (TypeError, ValueError):
        return "—"


def fmt(v, unit: str = "", digits: int = 0) -> str:
    """Format with an explicit unit; missing values become an em dash."""
    try:
        if v is None or (isinstance(v, float) and math.isnan(v)) or pd.isna(v):
            return "—"
        return f"{float(v):.{digits}f}{unit}"
    except (TypeError, ValueError):
        return "—"


def label(t, fmtstr: str = "%a %I %p") -> str:
    try:
        s = pd.Timestamp(t).strftime(fmtstr).replace(" 0", " ")
        if s.startswith("0"):
            s = s[1:]  # '02 PM' -> '2 PM'
        return s
    except (TypeError, ValueError):
        return str(t)


# ------------------------------------------------------------------ precip
# QPF (expected liquid amount per hour) thresholds in inches, chosen to match
# common operational ranges. Intensity is judged ONLY on the forecast amount,
# never on the probability.
INTENSITY_BANDS = [
    (0.00, "No precipitation", "#5a6b7d"),
    (0.01, "Very light", "#9fd9ec"),
    (0.05, "Light", "#5fd0dd"),
    (0.12, "Moderate", "#45d6e8"),
    (0.25, "Heavy", "#ffb454"),
    (0.55, "Very heavy", "#ff5d6e"),
]

TRACE = 0.005  # below this, hourly amount is treated as a trace / no measurable signal


def intensity(qpf_in) -> tuple[str, str, float]:
    """(label, hex color, mid-band amount) from the hourly QPF in inches."""
    try:
        q = float(qpf_in)
    except (TypeError, ValueError):
        return "Unknown", "#5a6b7d", 0.0
    if pd.isna(q):
        return "Unknown", "#5a6b7d", 0.0
    q = max(q, 0.0)
    name, color = INTENSITY_BANDS[0][1], INTENSITY_BANDS[0][2]
    for lo, lbl, col in INTENSITY_BANDS:
        if q >= lo:
            name, color = lbl, col
    return name, color, q


def hourly_type(rain, snow, code=None) -> str:
    """Precip type for one hour, honoring freezing-rain weather codes."""
    try:
        rain = float(rain or 0.0)
        snow = float(snow or 0.0)
    except (TypeError, ValueError):
        return "Unknown"
    try:
        c = int(code) if code is not None and not pd.isna(code) else None
    except (TypeError, ValueError):
        c = None
    if c in (66, 67) or (c in (56, 57) and rain > 0):
        return "Freezing rain"
    if snow > TRACE and rain > TRACE:
        return "Rain / snow mix"
    if snow > TRACE:
        return "Snow"
    if rain > TRACE:
        return "Rain"
    return "None"


def precip_windows(hourly: pd.DataFrame) -> dict:
    """Rain start/end, peak period and totals — derived only from hourly amounts.

    When no measurable amount is forecast but probabilities are elevated, the
    result says so explicitly instead of inventing a start time.
    """
    out = {"start": None, "end": None, "peak": None, "peak_qpf": None, "peak_pop": None,
           "qpf_total": 0.0, "snow_total": 0.0, "max_pop": 0.0, "measurable": False,
           "possible_only": False}
    if hourly.empty:
        return out
    qpf = pd.to_numeric(hourly.get("precipitation"), errors="coerce").fillna(0.0).clip(lower=0)
    snow = pd.to_numeric(hourly.get("snowfall"), errors="coerce").fillna(0.0).clip(lower=0)
    pop = pd.to_numeric(hourly.get("precipitation_probability"), errors="coerce")
    out["qpf_total"] = float(qpf.sum())
    out["snow_total"] = float(snow.sum())
    out["max_pop"] = float(pop.max()) if pop.notna().any() else 0.0
    wet = hourly[qpf > TRACE]
    if not wet.empty:
        out.update({"measurable": True, "start": wet["time"].iloc[0], "end": wet["time"].iloc[-1]})
        peak_i = qpf.idxmax()
        out["peak"], out["peak_qpf"] = hourly["time"].iloc[peak_i], float(qpf.iloc[peak_i])
    elif out["max_pop"] >= 20:
        out["possible_only"] = True
        pop_max_i = pop.idxmax()
        out["peak_pop"] = float(pop.iloc[pop_max_i])
        out["peak"] = hourly["time"].iloc[pop_max_i]
    return out


def accumulation(qpf: pd.Series, snow: pd.Series) -> pd.DataFrame:
    """Cumulative rain-equivalent and snow accumulations, stepped per hour."""
    q = pd.to_numeric(qpf, errors="coerce").fillna(0.0).clip(lower=0)
    s = pd.to_numeric(snow, errors="coerce").fillna(0.0).clip(lower=0)
    return pd.DataFrame({"qpf_cum": q.cumsum(), "snow_cum": s.cumsum()})


def snow_rain_transitions(hourly: pd.DataFrame) -> list[tuple[pd.Timestamp, str, str]]:
    """Hours where the hourly precipitation type changes (e.g. rain -> snow)."""
    out = []
    prev = None
    if hourly.empty:
        return out
    for _, r in hourly.iterrows():
        t = hourly_type(r.get("rain"), r.get("snowfall"), r.get("weather_code"))
        if t in ("None", "Unknown"):
            continue
        if prev is not None and t != prev:
            out.append((r["time"], prev, t))
        prev = t
    return out


# ------------------------------------------------------------------ wind
def angular_delta(a: float, b: float) -> float:
    d = (float(a) - float(b)) % 360.0
    return d if d <= 180 else 360 - d


def mean_direction(dirs: pd.Series) -> float | None:
    """Circular mean of wind directions in degrees (None if no valid data)."""
    vals = pd.to_numeric(dirs, errors="coerce").dropna()
    if vals.empty:
        return None
    rad = np.deg2rad(vals.to_numpy(dtype=float))
    return float(np.rad2deg(math.atan2(float(np.sin(rad).mean()), float(np.cos(rad).mean()))) % 360)


def direction_shifts(times: pd.Series, dirs: pd.Series, block_hours: int = 6, threshold: float = 45.0) -> list[dict]:
    """Detect meaningful wind-direction shifts between consecutive time blocks."""
    if len(times) == 0:
        return []
    df = pd.DataFrame({"time": pd.to_datetime(times), "dir": pd.to_numeric(dirs, errors="coerce")}).dropna()
    if df.empty:
        return []
    shifts = []
    prev_mean, prev_end = None, None
    for start in range(0, len(df), block_hours):
        chunk = df.iloc[start:start + block_hours]
        m = mean_direction(chunk["dir"])
        if m is None:
            continue
        if prev_mean is not None and angular_delta(m, prev_mean) >= threshold:
            shifts.append({"time": chunk["time"].iloc[0], "from": direction(prev_mean),
                           "to": direction(m), "delta": angular_delta(m, prev_mean),
                           "since": prev_end})
        prev_mean, prev_end = m, chunk["time"].iloc[-1]
    return shifts


def peak_hour(df: pd.DataFrame, col: str) -> pd.Series | None:
    if df.empty or col not in df or df[col].notna().sum() == 0:
        return None
    return df.loc[df[col].idxmax()]
