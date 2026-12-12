"""WINDLINE visual system: themes, shared CSS, HTML card/table helpers."""
from __future__ import annotations

import html as _html
import json
from pathlib import Path

SETTINGS_PATH = Path(__file__).resolve().parent.parent / ".windline_settings.json"
FAVICON = Path(__file__).resolve().parent.parent / "assets" / "favicon.png"

# ------------------------------------------------------------------ themes
# Every theme drives both the CSS (via CSS custom properties) and the Plotly
# charts (via the `chart` palette), so switching themes restyles everything.
THEMES: dict[str, dict] = {
    "Black": {
        "swatch": "#0a0c10",
        "vars": {
            "--bg": "#070809",
            "--bg1": "rgba(120,130,145,.06)", "--bg2": "rgba(90,100,115,.05)",
            "--panel": "#0e1013", "--panel2": "#131519", "--panel3": "#181b21",
            "--line": "#22252c", "--line2": "#2e323b",
            "--text": "#f2f4f8", "--muted": "#9aa3b2", "--dim": "#6b7482",
            "--cyan": "#45d6e8", "--cyan-soft": "rgba(69,214,232,.14)",
            "--accent": "#e8ecf3", "--accent-soft": "rgba(232,236,243,.10)",
            "--accent2": "#8f9aa8", "--accent-contrast": "#0a0c10", "--warn": "#ffb454",
            "--blue": "#7cb5ff", "--violet": "#a78bfa", "--snow": "#cfe4ff",
            "--green": "#5ce5a0", "--red": "#ff5d6e", "--hoverrow": "rgba(232,236,243,.05)",
        },
        "chart": {
            "template": "plotly_dark",
            "text": "#c9cfd8", "grid": "#24272e", "accent": "#45d6e8",
            "amber": "#ffb454", "violet": "#a78bfa", "blue": "#7cb5ff",
            "green": "#5ce5a0", "red": "#ff5d6e", "snow": "#cfe4ff", "pop": "#a5f3d0",
            "paper": "rgba(0,0,0,0)",
        },
        "hero": ("radial-gradient(620px 260px at 88% -30%,rgba(232,236,243,.09),transparent 65%),"
                 "linear-gradient(120deg,#111318 0%,#181b22 52%,#13151a 100%)"),
    },
    "White": {
        "swatch": "#f4f6f9",
        "vars": {
            "--bg": "#f4f6f9",
            "--bg1": "rgba(20,30,45,.04)", "--bg2": "rgba(60,80,110,.04)",
            "--panel": "#ffffff", "--panel2": "#f8fafc", "--panel3": "#eef1f5",
            "--line": "#e2e7ee", "--line2": "#cdd5e0",
            "--text": "#0f141a", "--muted": "#5a6675", "--dim": "#8a95a3",
            "--cyan": "#0aa8c0", "--cyan-soft": "rgba(10,168,192,.10)",
            "--accent": "#0f141a", "--accent-soft": "rgba(15,20,26,.07)",
            "--accent2": "#0d7fd4", "--accent-contrast": "#ffffff", "--warn": "#b96a00",
            "--blue": "#0d7fd4", "--violet": "#6d4fc4", "--snow": "#5b84b8",
            "--green": "#0d8a56", "--red": "#d33348", "--hoverrow": "rgba(15,20,26,.04)",
        },
        "chart": {
            "template": "plotly_white",
            "text": "#415061", "grid": "#e3e9f0", "accent": "#0d7fd4",
            "amber": "#d98a1a", "violet": "#6d4fc4", "blue": "#0d7fd4",
            "green": "#0d8a56", "red": "#d33348", "snow": "#5b84b8", "pop": "#0d9a6c",
            "paper": "rgba(0,0,0,0)",
        },
        "hero": ("radial-gradient(620px 260px at 88% -30%,rgba(15,20,26,.06),transparent 65%),"
                 "linear-gradient(120deg,#ffffff 0%,#f4f7fb 52%,#eef2f8 100%)"),
    },
}

DEFAULT_SETTINGS = {"theme": "Black", "radar_opacity": 70, "radar_speed": "Normal"}

# themes that existed before the Black/White simplification
_LEGACY_THEMES = {"Midnight": "Black", "Aurora": "Black", "Violet": "Black", "Ember": "Black",
                  "Jade": "Black", "Slate": "Black"}


def load_settings() -> dict:
    s = dict(DEFAULT_SETTINGS)
    try:
        s.update(json.loads(SETTINGS_PATH.read_text()))
    except (OSError, ValueError):
        pass
    s["theme"] = _LEGACY_THEMES.get(s.get("theme"), s.get("theme"))
    if s.get("theme") not in THEMES:
        s["theme"] = DEFAULT_SETTINGS["theme"]
    return s


def save_settings(settings: dict) -> None:
    try:
        SETTINGS_PATH.write_text(json.dumps(settings))
    except OSError:
        pass


CSS = r"""@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Sora:wght@600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root{
  --bg:#05070d; --panel:#0b1220; --panel2:#0f1829; --panel3:#132033;
  --line:#1c2a3e; --line2:#27394f;
  --text:#edf2f9; --muted:#8fa2b7; --dim:#66798e;
  --cyan:#45d6e8; --cyan-soft:rgba(69,214,232,.14);
  --accent:#45d6e8; --accent-soft:rgba(69,214,232,.14); --accent2:#2a7fd4;
  --amber:#ffb454; --violet:#a78bfa; --blue:#7cb5ff; --snow:#cfe4ff;
  --green:#5ce5a0; --red:#ff5d6e; --hoverrow:rgba(69,214,232,.06);
}
html,body,[class*="css"]{font-family:'Inter',sans-serif!important;color:var(--text)}
.stApp{background:
  radial-gradient(1100px 500px at 82% -8%, var(--bg1), transparent 60%),
  radial-gradient(900px 520px at -6% 55%, var(--bg2), transparent 60%),
  var(--bg)!important;color:var(--text)}
[data-testid="stHeader"]{background:transparent}
#MainMenu,footer{visibility:hidden}
[data-testid="stDecoration"],[data-testid="stStatusWidget"],[data-testid="stBaseButton-header"]{display:none}
[data-testid="stHeader"],
[data-testid="stHeader"] *{pointer-events:none!important}
[data-testid="stToolbar"]{background:transparent;pointer-events:none}
button,[data-testid="stBaseButton-secondary"]{pointer-events:auto!important}
button>*,[data-testid="stBaseButton-secondary"] *{pointer-events:none!important}
[data-testid="stToolbar"] button{pointer-events:auto}
/* ---------- layout ---------- */
.block-container{max-width:1420px;padding:1.1rem 2rem 2.8rem}
div[data-testid="column"]{min-width:0}

/* ---------- no sidebar - everything lives in the top bar ---------- */
[data-testid="stSidebar"]{display:none!important}

/* header row: brand / search / actions (the only text input + pill buttons in the app) */
.stTextInput{min-width:200px}
.stTextInput input{background:var(--panel)!important;border:1px solid var(--line2)!important;
  color:var(--text)!important;border-radius:99px!important;padding:9px 16px!important;font-size:.88rem!important;
  width:100%;transition:border-color .15s, box-shadow .15s}
.stTextInput input:focus{border-color:var(--accent2)!important;box-shadow:0 0 0 3px var(--accent-soft)!important;outline:none!important}
.stTextInput input::placeholder{color:var(--dim)}
.stTextInput label{display:none}
[data-testid="stBaseButton-secondary"],.stButton>button{border-radius:99px;border:1px solid var(--line2);background:var(--panel);color:var(--muted);
  font-weight:600;font-size:.85rem;padding:8px 15px;transition:border-color .15s,color .15s,transform .15s}
[data-testid="stBaseButton-secondary"]:hover,.stButton>button:hover{border-color:var(--accent2);color:var(--text)}
[data-testid="stPopoverButton"]{border-radius:99px;border:1px solid var(--line2);background:var(--panel);color:var(--muted);
  font-size:1rem;padding:7px 14px;transition:border-color .15s,color .15s,transform .15s}
[data-testid="stPopoverButton"]:hover{border-color:var(--accent2);color:var(--text)}
[data-testid="stPopoverBody"]{background:var(--panel)!important;border:1px solid var(--line)!important;
  box-shadow:0 18px 44px rgba(0,0,0,.28)!important}
[data-testid="stPopoverBody"] [data-testid="stWidgetLabel"] p,
[data-testid="stPopoverBody"] .stMarkdown p{color:var(--text)!important}

/* nav pills - single horizontal row like a weather-site top nav */
[role="radiogroup"]>div{gap:8px}
[role="radiogroup"] [data-testid="stPillsItem"] button,
[role="radiogroup"] button{border-radius:99px!important;border:1px solid var(--line2)!important;
  background:var(--panel)!important;color:var(--muted)!important;font:600 .87rem 'Inter',sans-serif!important;
  padding:7px 17px!important;transition:all .15s ease}
[role="radiogroup"] [data-testid="stPillsItem"] button:hover,
[role="radiogroup"] button:hover{border-color:var(--accent2)!important;color:var(--text)!important}
[role="radiogroup"] [data-testid="stPillsItem"] button[aria-pressed="true"],
[role="radiogroup"] [data-testid="stPillsItem"] button[aria-checked="true"],
[role="radiogroup"] button[aria-pressed="true"],
[role="radiogroup"] button[aria-checked="true"],
[role="radiogroup"] [data-testid="stPillsItem"] button[data-checked="true"],
[role="radiogroup"] button[data-checked="true"]{background:var(--accent)!important;color:var(--accent-contrast,#0a0c10)!important;
  border-color:var(--accent)!important;font-weight:700!important}

/* polish: soft entrance, lift on hover, smooth theme cross-fade */
@keyframes wl-rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.block-container{animation:wl-rise .35s ease both}
.wl-card,.wl-kpi,.wl-modelrow,.wl-tablewrap{transition:border-color .2s ease, transform .2s ease, box-shadow .2s ease}
.wl-card:hover,.wl-kpi:hover,.wl-modelrow:hover{border-color:var(--line2);transform:translateY(-2px);
  box-shadow:0 10px 26px rgba(0,0,0,.18)}
.wl-hc{transition:border-color .15s ease, transform .15s ease}
.wl-hc:hover{transform:translateY(-3px)}
.wl-hero{transition:background .3s ease}
*{scrollbar-width:thin;scrollbar-color:var(--line2) transparent}
*::-webkit-scrollbar{width:9px;height:9px}
*::-webkit-scrollbar-thumb{background:var(--line2);border-radius:99px}
*::-webkit-scrollbar-track{background:transparent}
::selection{background:var(--accent2);color:#fff}

div[data-testid="stAlert"]{border-radius:12px;border:1px solid var(--line2);background:var(--panel2);color:var(--text)}
div[data-testid="stAlert"] p{font-size:.88rem}
[data-testid="stExpander"]{border:1px solid var(--line);border-radius:14px;background:var(--panel)}
[data-testid="stExpander"] summary{font-size:.9rem!important}
[data-testid="stExpander"] summary:hover{color:var(--accent)!important}
.stTabs [data-baseweb="tab"]{font-size:.9rem;padding:8px 6px}
.stTabs [data-baseweb="tab-highlight"]{background-color:transparent}
.stTabs [aria-selected="true"] p{color:var(--accent)!important;font-weight:700}
[data-testid="stSlider"] [role="slider"]{background-color:var(--accent)!important;border-color:var(--accent)!important}
[data-testid="stSelectbox"]>div>div{background:var(--panel2)!important;border-color:var(--line2)!important}
[data-testid="stDownloadButton"]>button{border-radius:11px;border:1px solid var(--line2);background:var(--panel2);color:var(--text);font-weight:600;font-size:.87rem}
[data-testid="stDownloadButton"]>button:hover{border-color:var(--accent);color:var(--accent)}

/* ---------- brand ---------- */
.wl-brand{display:flex;align-items:center;gap:11px;margin:0 0 12px}
.wl-mark{width:40px;height:40px;border-radius:12px;flex:none;display:grid;place-items:center;
  background:linear-gradient(145deg,var(--accent),var(--accent2));color:var(--bg);font:800 20px 'Sora';box-shadow:0 6px 22px var(--accent-soft)}
.wl-name{font:800 1.2rem 'Sora';letter-spacing:-.05em;color:var(--text);line-height:1}
.wl-tag{font:500 .55rem 'JetBrains Mono';letter-spacing:.2em;color:var(--muted);margin-top:3px}
.wl-eyebrow{font:600 .62rem 'Inter';letter-spacing:.14em;text-transform:uppercase;color:var(--dim);margin:14px 0 6px}
.wl-eyebrow:first-child{margin-top:0}

/* ---------- top bar ---------- */
.wl-topbar{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:0 0 16px}
.wl-pagetitle{font:800 1.7rem 'Sora';letter-spacing:-.035em;color:var(--text)}
.wl-pagesub{color:var(--muted);font-size:.88rem;margin-top:3px}
.wl-pill{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line2);border-radius:99px;padding:5px 13px;font:500 .68rem 'JetBrains Mono';letter-spacing:.05em;color:var(--muted);background:var(--panel);white-space:nowrap}
.wl-pill .dot{width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 10px var(--green)}
.wl-pill .dot.warm{background:var(--warn);box-shadow:0 0 10px var(--warn)}
.wl-pill .dot.cold{background:var(--accent);box-shadow:0 0 10px var(--accent)}

/* ---------- hero — big current-conditions card ---------- */
.wl-hero{position:relative;overflow:hidden;border:1px solid var(--line2);border-radius:24px;padding:28px 34px 24px;
  background:var(--hero-bg);box-shadow:0 20px 50px rgba(0,0,0,.25)}
.wl-hero .wl-eyebrow{margin:0 0 10px;color:var(--muted)}
.wl-hero .place{font:600 .95rem 'Inter';color:var(--muted);display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.wl-hero .place .lt{color:var(--dim);font-size:.82rem;margin-left:6px}
.wl-hero .mainrow{display:flex;align-items:center;gap:26px;margin:6px 0 4px}
.wl-hero .temp{font:800 clamp(4.4rem,8vw,6.4rem) 'Sora';letter-spacing:-.07em;line-height:1;color:var(--text)}
.wl-hero .condcol{display:flex;flex-direction:column;gap:4px}
.wl-hero .wxicon{font-size:3.4rem;line-height:1;filter:drop-shadow(0 10px 20px rgba(0,0,0,.35))}
.wl-hero .cond{font:600 1.25rem 'Sora';color:var(--text)}
.wl-hero .statline{display:flex;flex-wrap:wrap;margin-top:18px;border-top:1px solid var(--line2);padding-top:16px}
.wl-hero .stat{padding:0 26px;border-left:1px solid var(--line2)}
.wl-hero .stat:first-child{padding-left:0;border-left:none}
.wl-hero .stat .sl{font:600 .64rem 'Inter';letter-spacing:.1em;text-transform:uppercase;color:var(--dim)}
.wl-hero .stat .sv{font:700 1.15rem 'Sora';color:var(--text);margin-top:4px;letter-spacing:-.02em}

/* ---------- cards ---------- */
.wl-card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:16px 18px}
.wl-card .lab{font:600 .64rem 'Inter';letter-spacing:.1em;text-transform:uppercase;color:var(--dim)}
.wl-card .val{font:800 1.6rem 'Sora';color:var(--text);margin-top:6px;letter-spacing:-.03em}
.wl-card .sub{font-size:.78rem;color:var(--muted);margin-top:5px;line-height:1.4}
.wl-kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:2px 0 4px}
@media(max-width:1100px){.wl-kpis{grid-template-columns:repeat(2,1fr)}}
.wl-kpi{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:16px 18px;min-height:98px}
.wl-kpi .lab{font:600 .64rem 'Inter';letter-spacing:.1em;text-transform:uppercase;color:var(--dim)}
.wl-kpi .val{font:800 1.7rem 'Sora';color:var(--text);margin-top:7px;letter-spacing:-.03em;white-space:nowrap}
.wl-kpi .val small{font-size:.8rem;color:var(--muted);font-weight:600;letter-spacing:0}
.wl-kpi .sub{font-size:.74rem;color:var(--muted);margin-top:5px}

/* ---------- hour strip ---------- */
.wl-strip{display:flex;gap:10px;overflow-x:auto;padding:4px 2px 12px;scrollbar-width:thin;scrollbar-color:var(--line2) transparent}
.wl-strip::-webkit-scrollbar{height:7px}
.wl-strip::-webkit-scrollbar-thumb{background:var(--line2);border-radius:99px}
.wl-hc{flex:0 0 104px;background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:13px 10px;text-align:center}
.wl-hc.now{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent-soft) inset}
.wl-hc .t{font:600 .68rem 'Inter';color:var(--muted);letter-spacing:.02em}
.wl-hc .ic{font-size:1.7rem;margin:8px 0 5px}
.wl-hc .v{font:800 1.3rem 'Sora';color:var(--text);letter-spacing:-.03em}
.wl-hc .g{font:600 .7rem 'Inter';color:var(--warn);margin-top:6px}
.wl-hc .p{font:500 .68rem 'Inter';color:var(--blue);margin-top:3px}

/* ---------- sections ---------- */
.wl-section{display:flex;align-items:baseline;gap:12px;margin:26px 0 6px;flex-wrap:wrap}
.wl-section h3{margin:0!important;font-size:1.22rem!important;letter-spacing:-.02em!important}
.wl-section .note{color:var(--muted);font-size:.8rem}

/* ---------- alerts ---------- */
.wl-alert{display:flex;gap:13px;align-items:flex-start;border:1px solid var(--red);border-left:4px solid var(--red);
  background:var(--panel2);border-radius:14px;padding:14px 17px;margin:7px 0}
.wl-alert .ic{font-size:1.3rem;margin-top:1px}
.wl-alert .evt{font:700 1rem 'Sora';color:var(--text)}
.wl-alert .sev{display:inline-block;border-radius:99px;border:1px solid var(--red);color:var(--red);font:600 .62rem 'JetBrains Mono';padding:2px 9px;letter-spacing:.08em;margin-left:9px;vertical-align:middle}
.wl-alert .body{color:var(--muted);font-size:.84rem;margin-top:4px;line-height:1.45}
.wl-alert .when{color:var(--dim);font-size:.72rem;margin-top:5px}

/* ---------- precip lab ---------- */
.wl-int{display:inline-block;border-radius:99px;padding:3px 10px;font:600 .64rem 'Inter';letter-spacing:.03em;white-space:nowrap}
.wl-prog{height:5px;border-radius:99px;background:var(--panel3);overflow:hidden;margin-top:7px}
.wl-prog>i{display:block;height:100%;border-radius:99px;background:var(--accent)}
.wl-start{border:1px solid var(--line2);border-left:4px solid var(--accent);background:var(--panel2);border-radius:13px;padding:12px 16px;margin:6px 0}
.wl-start .a{font:700 .95rem 'Sora';color:var(--text)}
.wl-start .b{font-size:.76rem;color:var(--muted);margin-top:3px;line-height:1.5}
.wl-tip{position:relative;display:inline-flex;align-items:center;justify-content:center;width:16px;height:16px;border-radius:50%;
  border:1px solid var(--line2);color:var(--muted);font:600 .6rem 'Inter';cursor:help;vertical-align:middle}
.wl-tip .wl-tipbox{display:none;position:absolute;bottom:calc(100% + 8px);left:50%;transform:translateX(-50%);width:250px;z-index:50;
  background:var(--panel3);border:1px solid var(--line2);border-radius:10px;padding:10px 12px;color:var(--text);font:400 .74rem/1.45 'Inter';text-align:left;box-shadow:0 14px 30px rgba(0,0,0,.35)}
.wl-tip:hover .wl-tipbox{display:block}
.wl-tip .wl-tipbox b{color:var(--accent)}

/* ---------- tables ---------- */
.wl-tablewrap{border:1px solid var(--line);border-radius:14px;overflow:auto;max-height:520px;background:var(--panel)}
.wl-table{width:100%;border-collapse:collapse;font-size:.84rem;color:var(--text)}
.wl-table th{position:sticky;top:0;background:var(--panel3);color:var(--muted);font:600 .66rem 'Inter';letter-spacing:.08em;text-transform:uppercase;text-align:left;padding:11px 14px;border-bottom:1px solid var(--line2);z-index:5;white-space:nowrap}
.wl-table td{padding:10px 14px;border-bottom:1px solid var(--line);white-space:nowrap}
.wl-table tr:last-child td{border-bottom:none}
.wl-table tbody tr:hover td{background:var(--hoverrow)}
.wl-table .num{text-align:right;font-variant-numeric:tabular-nums}
.wl-table .chip{display:inline-block;border-radius:99px;padding:3px 10px;font:600 .72rem 'Inter';white-space:nowrap}
.wl-table td:first-child{color:var(--muted);font-size:.8rem;white-space:nowrap}

/* ---------- misc ---------- */
.wl-note{border:1px solid var(--line2);border-radius:13px;padding:13px 16px;background:var(--panel2);color:var(--muted);font-size:.84rem;line-height:1.55}
.wl-note b{color:var(--text)}
.wl-empty{border:1px dashed var(--line2);border-radius:16px;padding:30px 24px;text-align:center;color:var(--muted);background:var(--panel)}
.wl-empty .ic{font-size:2rem;display:block;margin-bottom:9px}
.wl-empty .t{font:700 1rem 'Sora';color:var(--text)}
.wl-empty .s{font-size:.8rem;margin-top:6px;color:var(--dim)}
.wl-foot{border-top:1px solid var(--line);margin-top:34px;padding-top:14px;color:var(--dim);font-size:.72rem;line-height:1.6}
.wl-modelrow{display:flex;align-items:center;gap:16px;border:1px solid var(--line);border-radius:14px;padding:13px 17px;margin:7px 0;background:var(--panel)}
.wl-modelrow .mid{font:800 1rem 'Sora';width:78px;flex:none;color:var(--text)}
.wl-modelrow .mdesc{flex:1;color:var(--muted);font-size:.82rem;line-height:1.4}
.wl-status{display:inline-flex;align-items:center;gap:6px;border-radius:99px;padding:4px 11px;font:600 .64rem 'Inter';letter-spacing:.04em;white-space:nowrap}
.wl-status.ok{border:1px solid var(--green);color:var(--green);background:var(--panel)}
.wl-status.off{border:1px solid var(--line2);color:var(--muted);background:var(--panel)}
.wl-status.bad{border:1px solid var(--red);color:var(--red);background:var(--panel)}
.wl-obs{position:absolute;left:50%;top:14px;transform:translateX(-50%);z-index:800;background:var(--panel);border:1px solid var(--line2);
  border-radius:99px;padding:7px 15px;font:500 .68rem 'JetBrains Mono';color:var(--text);letter-spacing:.05em;display:flex;align-items:center;gap:10px;white-space:nowrap}
[data-testid="stDataFrame"]{border:1px solid var(--line);border-radius:14px;overflow:hidden}

/* ---------- mobile ---------- */
@media(max-width:820px){
  /* header stacks: brand, then search, then actions */
  .stTextInput{min-width:0;width:100%}
  .stTextInput input{min-width:0;width:100%}
  /* pills become a horizontally scrollable strip */
  [role="radiogroup"]{overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}
  [role="radiogroup"]::-webkit-scrollbar{display:none}
  [role="radiogroup"] [data-testid="stPillsItem"] button,
  [role="radiogroup"] button{padding:9px 18px!important;font-size:.95rem!important;white-space:nowrap}
  /* tighter page density */
  [data-testid="stMainBlockContainer"],section.stMain [data-testid="stAppViewBlockContainer"]{padding:.7rem .8rem 4rem!important}
  .wl-pagetitle{font-size:1.35rem}
  .wl-hero{padding:18px 18px 16px;border-radius:18px}
  .wl-hero .mainrow{gap:16px}
  .wl-hero .temp{font-size:3.6rem}
  .wl-hero .wxicon{font-size:2.6rem}
  .wl-hero .cond{font-size:1.05rem}
  .wl-hero .stat{padding:0 14px 0 0;margin:4px 14px 4px 0;border-left:none}
  .wl-hero .stat .sv{font-size:1rem}
  .wl-kpis{grid-template-columns:repeat(2,1fr)!important}
  .wl-kpi{min-height:0;padding:13px 15px}
  .wl-kpi .val{font-size:1.4rem}
  .wl-section h3{font-size:1.12rem!important}
  .wl-foot{font-size:.64rem;line-height:1.45}
}
@media(max-width:480px){
  .wl-kpis{grid-template-columns:1fr 1fr!important}
  .wl-hero .temp{font-size:3rem}
}
"""


def esc(value: object) -> str:
    return _html.escape(str(value))


def eyebrow(text: str) -> str:
    return f"<div class='wl-eyebrow'>{esc(text)}</div>"


def section(title: str, note: str = "") -> str:
    n = f"<span class='note'>{note}</span>" if note else ""
    return f"<div class='wl-section'><h3>{esc(title)}</h3>{n}</div>"


def tip(term: str, explanation: str) -> str:
    return (f"<span class='wl-tip'>?<span class='wl-tipbox'><b>{esc(term)}</b>"
            f"<br>{esc(explanation)}</span></span>")


def state_panel(icon: str, title: str, subtitle: str = "") -> str:
    sub = f"<div class='s'>{esc(subtitle)}</div>" if subtitle else ""
    return f"<div class='wl-empty'><span class='ic'>{icon}</span><div class='t'>{esc(title)}</div>{sub}</div>"


def status_pill(text: str, kind: str = "ok") -> str:
    return f"<span class='wl-status {kind}'>{esc(text)}</span>"


def int_chip(label: str, color: str, text_color: str = "#06121b") -> str:
    return f"<span class='wl-int' style='background:{color};color:{text_color}'>{esc(label)}</span>"


# ------------------------------------------------------------------ tables
def value_chip(text: str, color: str, text_color: str = "") -> str:
    tc = f";color:{text_color}" if text_color else ""
    return f"<span class='chip' style='background:{color}20;border:1px solid {color}55{tc}'>{esc(text)}</span>"


def render_table(columns: list[dict], rows: list[list], max_height: int = 520) -> str:
    """A styled HTML table replacing raw dataframes.

    columns: dicts with keys: label, width (optional), num (right-align),
             html (render cell content as-is, e.g. chips).
    """
    ths = "".join(
        f"<th style='text-align:{'right' if c.get('num') else 'left'}"
        f"{';width:' + str(c['width']) if c.get('width') else ''}'>{esc(c['label'])}</th>"
        for c in columns)
    trs = []
    for row in rows:
        tds = []
        for c, cell in zip(columns, row):
            align = "num" if c.get("num") else ""
            content = cell if c.get("html") else esc(cell)
            tds.append(f"<td class='{align}'>{content}</td>")
        trs.append(f"<tr>{''.join(tds)}</tr>")
    return (f"<div class='wl-tablewrap' style='max-height:{max_height}px'>"
            f"<table class='wl-table'><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>")


def render_css(theme: dict) -> None:
    import streamlit as st
    root = ":root{" + ";".join(f"{k}:{v}" for k, v in theme["vars"].items()) + "}"
    root += (f".wl-hero{{background:{theme['hero']}}}"
             f".stApp{{background:radial-gradient(1100px 500px at 82% -8%,{theme['vars']['--bg1']},transparent 60%),"
             f"radial-gradient(900px 520px at -6% 55%,{theme['vars']['--bg2']},transparent 60%),{theme['vars']['--bg']}!important}}")
    # theme vars must come AFTER the base stylesheet or the dark :root always wins
    st.markdown(f"<style>{CSS}{root}</style>", unsafe_allow_html=True)
