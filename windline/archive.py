"""WINDLINE local archive (SQLite).

Schema:
  snapshots      per-load condition snapshots
  forecast_runs  verification-grade rows: model, run time, lead time, forecast values,
                 with observed columns reserved for later verification
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pandas as pd

DB_PATH = Path(os.environ.get("WINDLINE_DB_PATH", str(Path(__file__).resolve().parent.parent / "data" / "windline_archive.sqlite")))

SNAPSHOT_COLUMNS = [
    "saved_at", "location", "latitude", "longitude", "temp", "gust_mph",
    "wind_mph", "precip_in", "rain_probability",
]

RUN_COLUMNS = [
    "saved_at_utc", "model", "location", "latitude", "longitude",
    "valid_time_utc", "lead_hours",
    "forecast_temp_f", "forecast_gust_mph", "forecast_wind_mph",
    "forecast_precip_in", "forecast_rain_in", "forecast_snow_in", "forecast_pop_pct",
    "observed_temp_f", "observed_gust_mph", "observed_wind_mph", "observed_precip_in",
    "observed_at_utc",
]


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH), timeout=30)
    con.execute("PRAGMA journal_mode=WAL")
    return con


def init_db() -> None:
    """Create/migrate the schema non-destructively (existing records are preserved)."""
    with connect() as con:
        cur = con.cursor()
        cur.execute(
            """CREATE TABLE IF NOT EXISTS snapshots(
                saved_at TEXT, location TEXT, latitude REAL, longitude REAL,
                temp REAL, gust_mph REAL, wind_mph REAL, precip_in REAL, rain_probability REAL)"""
        )
        # Legacy databases created before WAL/strict typing still work as-is.
        cur.execute(
            """CREATE TABLE IF NOT EXISTS forecast_runs(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                saved_at_utc TEXT NOT NULL,
                model TEXT NOT NULL,
                location TEXT NOT NULL,
                latitude REAL, longitude REAL,
                valid_time_utc TEXT NOT NULL,
                lead_hours REAL,
                forecast_temp_f REAL, forecast_gust_mph REAL, forecast_wind_mph REAL,
                forecast_precip_in REAL, forecast_rain_in REAL, forecast_snow_in REAL,
                forecast_pop_pct REAL,
                observed_temp_f REAL, observed_gust_mph REAL, observed_wind_mph REAL,
                observed_precip_in REAL, observed_at_utc TEXT)"""
        )
        cur.execute("CREATE INDEX IF NOT EXISTS idx_runs_loc ON forecast_runs(location, model, valid_time_utc)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_runs_time ON forecast_runs(saved_at_utc)")
        con.commit()


# ------------------------------------------------------------------ writes
def save_snapshot(location: str, lat: float, lon: float, temp, gust_mph, wind_mph, precip_in, pop_pct,
                  saved_at_utc: str) -> None:
    with connect() as con:
        con.execute(
            f"INSERT INTO snapshots({','.join(SNAPSHOT_COLUMNS)}) VALUES(?,?,?,?,?,?,?,?,?)",
            (saved_at_utc, location, lat, lon, temp, gust_mph, wind_mph, precip_in, pop_pct),
        )


def _recent_run_exists(model: str, location: str, within_minutes: int = 30) -> bool:
    """Throttle archive writes so browsing does not flood the verification table."""
    with connect() as con:
        row = con.execute(
            "SELECT MAX(saved_at_utc) FROM forecast_runs WHERE model=? AND location=?",
            (model, location),
        ).fetchone()
    last = row[0] if row else None
    if not last:
        return False
    last_ts = pd.to_datetime(last, utc=True, errors="coerce")
    if pd.isna(last_ts):
        return False
    return (pd.Timestamp.now(tz="UTC") - last_ts) < pd.Timedelta(minutes=within_minutes)


def save_forecast_runs(model: str, location: str, lat: float, lon: float,
                       points: list[dict], throttle_minutes: int = 30) -> int:
    """Archive one model's hourly forecast for future verification.

    ``points`` items need: valid_time_utc, lead_hours, forecast_temp_f,
    forecast_gust_mph, forecast_wind_mph, forecast_precip_in, forecast_rain_in,
    forecast_snow_in, forecast_pop_pct. Observed columns are left NULL until an
    observation pipeline fills them.
    """
    if not points or _recent_run_exists(model, location, throttle_minutes):
        return 0
    rows = []
    for p in points:
        rows.append((
            p.get("saved_at_utc"), model, location, lat, lon,
            p.get("valid_time_utc"), p.get("lead_hours"),
            p.get("forecast_temp_f"), p.get("forecast_gust_mph"), p.get("forecast_wind_mph"),
            p.get("forecast_precip_in"), p.get("forecast_rain_in"), p.get("forecast_snow_in"),
            p.get("forecast_pop_pct"),
            None, None, None, None, None,
        ))
    with connect() as con:
        con.executemany(
            f"INSERT INTO forecast_runs({','.join(RUN_COLUMNS)}) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
    return len(rows)


# ------------------------------------------------------------------ reads
def load_snapshots(location: str | None = None, limit: int = 500) -> pd.DataFrame:
    """Legacy snapshots. Empty database -> empty DataFrame (no crash)."""
    try:
        with connect() as con:
            if location:
                df = pd.read_sql_query(
                    "SELECT * FROM snapshots WHERE location=? ORDER BY saved_at DESC LIMIT ?",
                    con, params=(location, int(limit)),
                )
            else:
                df = pd.read_sql_query(
                    "SELECT * FROM snapshots ORDER BY saved_at DESC LIMIT ?", con, params=(int(limit),)
                )
        return df
    except sqlite3.Error:
        return pd.DataFrame(columns=SNAPSHOT_COLUMNS)


def load_runs(location: str | None = None, limit: int = 2000) -> pd.DataFrame:
    """Verification-grade forecast runs. Empty database -> empty DataFrame."""
    try:
        with connect() as con:
            if location:
                df = pd.read_sql_query(
                    "SELECT * FROM forecast_runs WHERE location=? ORDER BY saved_at_utc DESC, valid_time_utc ASC LIMIT ?",
                    con, params=(location, int(limit)),
                )
            else:
                df = pd.read_sql_query(
                    "SELECT * FROM forecast_runs ORDER BY saved_at_utc DESC, valid_time_utc ASC LIMIT ?",
                    con, params=(int(limit),),
                )
        return df
    except sqlite3.Error:
        return pd.DataFrame(columns=RUN_COLUMNS)


def run_stats() -> pd.DataFrame:
    """Per-model archive coverage used by the Model Desk status board."""
    try:
        with connect() as con:
            df = pd.read_sql_query(
                """SELECT model,
                          COUNT(*) AS archived_points,
                          MIN(saved_at_utc) AS first_run,
                          MAX(saved_at_utc) AS last_run,
                          SUM(CASE WHEN observed_at_utc IS NOT NULL THEN 1 ELSE 0 END) AS verified_points
                   FROM forecast_runs GROUP BY model ORDER BY model""",
                con,
            )
        return df
    except sqlite3.Error:
        return pd.DataFrame(columns=["model", "archived_points", "first_run", "last_run", "verified_points"])


def export_runs_csv() -> bytes | None:
    df = load_runs(limit=100000)
    if df.empty:
        return None
    return df.to_csv(index=False).encode("utf-8")
