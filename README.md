# WINDLINE — Weather Made Clear

A nationwide US weather platform built on Python + Streamlit. Eight switchable
themes, a beginner-friendly Precipitation Lab, a clean animated radar with real
frame timestamps, an SQLite forecast archive, per-model comparisons (HRRR, GFS,
ECMWF, NBM), and National Weather Service alerts — all keyless.

## Pages

Navigation is grouped in the sidebar: **Forecast** (Today · Hourly · 10 Day), **In depth** (Rain · Wind · Models), **Radar & maps** (Radar) and **More** (History · About).

| Page | What it does |
|---|---|
| **Today** | Big current-conditions hero card, active NWS alerts, KPI tiles, 12-hour strip, precipitation signal, 5-day outlook |
| **Hourly** | 24/48/72-hour temperature and wind charts plus a fully unit-labeled table |
| **Rain** | Hourly cards with PoP (%), QPF (in), intensity categories, rain window, peak period, snow/rain transitions, accumulation charts, hover term explanations |
| **10 Day** | Daily temperature-range chart, gust chart and day cards with PoP / QPF / Gust |
| **Wind** | Sustained wind and gusts in mph, gust timeline, daily max gusts, direction-shift detection, peak timing |
| **Radar** | Smoothed RainViewer national radar — replay the last two hours with a Play/Pause frame loop, real scan timestamps, adjustable intensity and speed. **No API key, no watermark** |
| **Models** | Real HRRR, GFS, ECMWF and NBM hourly runs via the Open-Meteo model gateway; spread, peak timing, archive coverage. RRFS is honestly labeled *not connected* |
| **History** | Everything WINDLINE has forecast: a browsable forecast log with CSV export, plus per-visit condition snapshots |
| **About** | Data sources, method, limitations and a plain-language glossary |

## Themes & settings

Open **⚙ Settings** at the bottom of the sidebar to personalize WINDLINE:

- **Theme** — Midnight, Aurora, Violet, Ember, Jade, Slate (dark) and Daylight, Rose (light). Charts, tables and controls all follow the theme.
- **Radar intensity** — how strongly radar returns paint the map (20–100 %).
- **Radar animation speed** — Slow / Normal / Fast for the frame loop.

Choices are saved to `.windline_settings.json` next to the app and restored on
the next launch. Delete that file to return to defaults.

## Run on Windows

1. Install [Python 3.10+](https://www.python.org/downloads/) — tick *“Add Python to PATH”* during setup.
2. Extract this folder anywhere.
3. Double-click **`run_windline.bat`**. It installs the dependencies and opens the app in your browser.

Or from a terminal:

```bat
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## API keys

**None are required.** All integrations are documented, public, keyless services:

- Forecast + per-model guidance: [Open-Meteo](https://open-meteo.com/en/docs)
- Alerts: [National Weather Service API](https://www.weather.gov/documentation/services-web-api)
- Radar frames: [RainViewer public API](https://www.rainviewer.com/radar-history) — aggregated from national weather services, keyless and watermark-free
- Basemap: Esri World Dark Gray tiles (keyless)

- Alerts: [National Weather Service API](https://www.weather.gov/documentation/services-web-api)
## Units

Fahrenheit (°F), miles per hour (mph), inches (in). Every wind value carries an
explicit `mph`; probabilities (`PoP %`) are always shown separately from
amounts (`QPF in`).

## Data honesty

- Precipitation timing, intensity and accumulation are derived **only** from
  hourly forecast fields. When no measurable amount is forecast, WINDLINE says
  "chance only" instead of inventing a start time.
- The Model Desk shows a model as available only after its data was actually
  retrieved; failures, delays and missing values are labeled distinctly.
  Medians shown are statistics of retrieved runs — not an "AI forecast".
- No AI correction/consensus is active. The `forecast_runs` archive table
  stores model, run time, lead time and forecast values so verification and
  weighted consensus can be built later, validated chronologically out of
  sample.

## Project files

```
app.py                      Streamlit application (nine grouped pages)
windline/                   Package: theme, data, archive, process, charts
data/windline_archive.sqlite  Local archive (created/migrated automatically)
requirements.txt            Dependencies
run_windline.bat            Windows launcher
.env.example                Environment-variable template (no keys needed)
```

Forecast guidance is not an official warning — always follow your local
National Weather Service office for watches, warnings and advisories.
