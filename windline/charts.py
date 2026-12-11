"""WINDLINE chart library (Plotly). Theme-aware, minimal chrome, friendly hovers."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

# Palette is swapped at runtime by the Settings panel (see theme.THEMES).
PAL = {
    "template": "plotly_dark",
    "text": "#c7d5e3", "grid": "#22334a", "accent": "#45d6e8",
    "amber": "#ffb454", "violet": "#a78bfa", "blue": "#7cb5ff",
    "green": "#5ce5a0", "red": "#ff5d6e", "snow": "#cfe4ff", "pop": "#a5f3d0",
    "paper": "rgba(0,0,0,0)",
}


def set_palette(chart: dict) -> None:
    PAL.clear()
    PAL.update(chart)


BARE_CONFIG = {"displayModeBar": False}


def styled(fig: go.Figure, height: int = 320, legend: bool = True) -> go.Figure:
    fig.update_layout(
        template=PAL["template"], paper_bgcolor=PAL["paper"], plot_bgcolor=PAL["paper"],
        font={"color": PAL["text"], "family": "Inter, sans-serif", "size": 12},
        height=height, margin=dict(l=14, r=20, t=18, b=26),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0,
                    bgcolor="rgba(0,0,0,0)", font=dict(size=11)),
        hovermode="x unified",
        hoverlabel=dict(font=dict(family="Inter", size=12.5), align="left"),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=PAL["grid"],
                     tickfont=dict(size=10.5), nticks=9)
    fig.update_yaxes(gridcolor=PAL["grid"], zeroline=False, tickfont=dict(size=10.5),
                     gridwidth=1)
    return fig


def _x(fig: go.Figure) -> go.Figure:
    fig.update_xaxes(tickformat="%a %I%p", ticklabelmode="period")
    return fig


# ------------------------------------------------------------------ charts
def temp_chart(df, height: int = 300) -> go.Figure:
    lo = df["temperature_2m"].min()
    hi = df["apparent_temperature"].max()
    pad = max((hi - lo) * 0.15, 1.5)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["time"], y=df["temperature_2m"], name="Actual temp",
        line=dict(color=PAL["accent"], width=3), mode="lines",
        fill="tozeroy", fillcolor="rgba(0,0,0,0)",
        customdata=df["temperature_2m"],
        hovertemplate="%{x|%a %I %p}<br><b>%{customdata:.1f}°F</b><extra>Temp</extra>"))
    # soft gradient band between actual and feels-like
    fig.add_trace(go.Scatter(
        x=pd.concat([df["time"], df["time"][::-1]]),
        y=pd.concat([df["apparent_temperature"], df["temperature_2m"][::-1]]),
        name="Feels like", fill="tonexty", fillcolor="rgba(160,120,255,.10)",
        line=dict(color=PAL["violet"], width=1.8, dash="dot"), mode="lines",
        hovertemplate="%{x|%a %I %p}<br><b>%{y:.1f}°F</b><extra>Feels like</extra>"))
    fig.update_layout(yaxis_title="Temperature (°F)")
    fig.update_yaxes(range=[lo - pad, hi + pad])
    return styled(_x(fig), height)


def wind_chart(df, height: int = 300) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["time"], y=df["wind_speed_10m"], name="Wind",
        marker_color=PAL["accent"], opacity=.42, marker_line_width=0,
        hovertemplate="%{x|%a %I %p}<br><b>%{y:.0f} mph</b><extra>Wind</extra>"))
    fig.add_trace(go.Scatter(
        x=df["time"], y=df["wind_gusts_10m"], name="Gusts",
        line=dict(color=PAL["amber"], width=3), mode="lines",
        hovertemplate="%{x|%a %I %p}<br><b>%{y:.0f} mph</b><extra>Gust</extra>"))
    fig.update_layout(yaxis_title="Wind speed (mph)")
    return styled(_x(fig), height)


def _qpf_dtick(max_val: float) -> float:
    for step in (0.005, 0.01, 0.02, 0.05, 0.1, 0.25, 0.5, 1.0):
        if max_val <= step * 4:
            return step
    return 2.0


def precip_chart(df, height: int = 330) -> go.Figure:
    """QPF bars + PoP band, both axes with friendly round ticks and unit-formatted hovers."""
    fig = go.Figure()
    qmax = float(pd.to_numeric(df["precipitation"], errors="coerce").max() or 0)
    fig.add_trace(go.Bar(
        x=df["time"], y=df["precipitation"], name="Rainfall amount",
        marker_color=PAL["accent"], opacity=.9, marker_line_width=0,
        hovertemplate="%{x|%a %I %p}<br><b>%{y:.2f} in</b> expected<extra>QPF</extra>"))
    fig.add_trace(go.Scatter(
        x=df["time"], y=df["precipitation_probability"], name="Chance of rain",
        yaxis="y2", line=dict(color=PAL["pop"], width=3), mode="lines",
        fill="tozeroy", fillcolor="rgba(0,0,0,0)",
        customdata=df["precipitation_probability"],
        hovertemplate="%{x|%a %I %p}<br><b>%{customdata:.0f}%</b> chance<extra>PoP</extra>"))
    fig.update_layout(
        yaxis=dict(title="Rainfall (in)", tickformat=".2f",
                   dtick=_qpf_dtick(max(qmax, 0.01))),
        yaxis2=dict(title="Chance (%)", overlaying="y", side="right", range=[0, 100],
                    tickvals=[0, 25, 50, 75, 100], ticktext=["0%", "25%", "50%", "75%", "100%"],
                    showgrid=False),
    )
    return styled(_x(fig), height)


def rain_snow_chart(df, height: int = 280) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=df["time"], y=df["rain"], name="Rain",
                         marker_color=PAL["blue"], marker_line_width=0,
                         hovertemplate="%{x|%a %I %p}<br><b>%{y:.2f} in</b><extra>Rain</extra>"))
    fig.add_trace(go.Bar(x=df["time"], y=df["snowfall"], name="Snow",
                         marker_color=PAL["snow"], marker_line_width=0,
                         hovertemplate="%{x|%a %I %p}<br><b>%{y:.2f} in</b><extra>Snow</extra>"))
    fig.update_layout(barmode="stack", yaxis=dict(title="Per hour (in)", tickformat=".2f"),
                      yaxis_tickformat=".2f")
    return styled(_x(fig), height)


def accumulation_chart(df, cum, height: int = 280) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["time"], y=cum["qpf_cum"], name="Rain total",
        line=dict(color=PAL["accent"], width=3), mode="lines", line_shape="spline",
        fill="tozeroy", fillcolor="rgba(69,214,232,.10)",
        hovertemplate="%{x|%a %I %p}<br><b>%{y:.2f} in</b> so far<extra>Accumulated</extra>"))
    if cum["snow_cum"].sum() > 0:
        fig.add_trace(go.Scatter(
            x=df["time"], y=cum["snow_cum"], name="Snow total",
            line=dict(color=PAL["snow"], width=2.6), mode="lines", line_shape="spline",
            hovertemplate="%{x|%a %I %p}<br><b>%{y:.2f} in</b><extra>Snow total</extra>"))
    fig.update_layout(yaxis=dict(title="Total so far (in)", tickformat=".2f"))
    return styled(_x(fig), height)


def temp_range_chart(daily, height: int = 340) -> go.Figure:
    """One rounded thermometer bar per day with high/low markers."""
    x = daily["time"].dt.strftime("%a %b %-d")
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=x, base=daily["temperature_2m_min"],
        y=daily["temperature_2m_max"] - daily["temperature_2m_min"],
        name="Range", marker_color=PAL["accent"], opacity=.55, marker_line_width=0, width=.5,
        customdata=pd.DataFrame({"lo": daily["temperature_2m_min"], "hi": daily["temperature_2m_max"]}),
        hovertemplate="%{x}<br><b>%{customdata[1]:.0f}°</b> high · <b>%{customdata[0]:.0f}°</b> low<extra></extra>"))
    fig.add_scatter(x=x, y=daily["temperature_2m_max"], name="High", mode="markers",
                    marker=dict(color=PAL["red"], size=8, symbol="line-ns", line=dict(width=2)),
                    hovertemplate="%{x}<br><b>%{y:.0f}°F</b> high<extra></extra>")
    fig.add_scatter(x=x, y=daily["temperature_2m_min"], name="Low", mode="markers",
                    marker=dict(color=PAL["blue"], size=8, symbol="line-ns", line=dict(width=2)),
                    hovertemplate="%{x}<br><b>%{y:.0f}°F</b> low<extra></extra>")
    fig.update_layout(yaxis=dict(title="Temperature (°F)"))
    return styled(fig, height)


def daily_gust_chart(daily, height: int = 300) -> go.Figure:
    x = daily["time"].dt.strftime("%a %b %-d")
    fig = go.Figure()
    fig.add_trace(go.Bar(x=x, y=daily["wind_gusts_10m_max"], name="Gusts",
                         marker_color=PAL["amber"], opacity=.85, marker_line_width=0, width=.5,
                         hovertemplate="%{x}<br><b>%{y:.0f} mph</b> peak gust<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=daily["wind_speed_10m_max"], name="Wind",
                             line=dict(color=PAL["accent"], width=2.6), mode="lines+markers",
                             hovertemplate="%{x}<br><b>%{y:.0f} mph</b> sustained<extra></extra>"))
    fig.update_layout(yaxis_title="Wind (mph)")
    return styled(fig, height)


def model_compare_chart(dfs: dict, col: str, unit: str, height: int = 340) -> go.Figure:
    """One line per model, only for models that actually returned data."""
    palette = [PAL["accent"], PAL["amber"], PAL["violet"], PAL["green"], PAL["red"]]
    nice = {"wind_gusts_10m": "Gusts", "wind_speed_10m": "Wind", "temperature_2m": "Temperature",
            "precipitation": "Rainfall", "precipitation_probability": "Chance of rain"}
    fig = go.Figure()
    for i, (name, df) in enumerate(dfs.items()):
        if df is None or df.empty or col not in df or df[col].notna().sum() == 0:
            continue
        fmt = ".2f" if col == "precipitation" else ".0f"
        fig.add_trace(go.Scatter(
            x=df["time"], y=df[col], name=name,
            line=dict(color=palette[i % len(palette)], width=2.4), mode="lines",
            hovertemplate=f"%{{x|%a %I %p}}<br><b>%{{y:{fmt}}} {unit}</b><extra>{name}</extra>"))
    fig.update_layout(yaxis_title=f"{nice.get(col, col)} ({unit})")
    return styled(_x(fig), height)


def model_spread_chart(dfs: dict, col: str, unit: str, height: int = 280) -> go.Figure:
    """Min/max envelope across the models that returned the variable."""
    series = [df.set_index("time")[col] for df in dfs.values()
              if df is not None and not df.empty and col in df and df[col].notna().sum() > 0]
    if not series:
        return styled(go.Figure(), height)
    both = pd.concat(series, axis=1).sort_index()
    lo, hi, med = both.min(axis=1), both.max(axis=1), both.median(axis=1)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=both.index, y=lo, name="Lowest model",
                             line=dict(width=0), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=both.index, y=hi, name="Highest model", line=dict(width=0),
                             fill="tonexty", fillcolor="rgba(167,139,250,.18)",
                             customdata=med,
                             hovertemplate="%{x|%a %I %p}<br>between <b>%{y:.1f}</b> and "
                                           "<b>%{customdata:.1f}</b><extra>Model range</extra>"))
    fig.add_trace(go.Scatter(x=both.index, y=med, name="Middle value",
                             line=dict(color=PAL["violet"], width=2.4, dash="dot"),
                             hovertemplate="%{x|%a %I %p}<br><b>%{y:.1f} " + unit + "</b><extra>Median</extra>"))
    nice = {"wind_gusts_10m": "Gusts", "wind_speed_10m": "Wind", "temperature_2m": "Temperature",
            "precipitation": "Rainfall", "precipitation_probability": "Chance of rain"}
    fig.update_layout(yaxis_title=f"{nice.get(col, col)} ({unit})")
    return styled(_x(fig), height)


def archive_gust_chart(hist, height: int = 300) -> go.Figure:
    t = pd.to_datetime(hist["saved_at"], errors="coerce", utc=True)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t, y=hist["gust_mph"], name="Gusts", mode="lines+markers",
                             line=dict(color=PAL["amber"], width=2.2), marker=dict(size=4),
                             hovertemplate="%{x|%b %d %I:%M %p} UTC<br><b>%{y:.1f} mph</b><extra>Gust</extra>"))
    fig.add_trace(go.Scatter(x=t, y=hist["wind_mph"], name="Wind", mode="lines+markers",
                             line=dict(color=PAL["accent"], width=1.8), marker=dict(size=4),
                             hovertemplate="%{x|%b %d %I:%M %p} UTC<br><b>%{y:.1f} mph</b><extra>Wind</extra>"))
    fig.update_layout(yaxis_title="Wind (mph)")
    return styled(fig, height)
