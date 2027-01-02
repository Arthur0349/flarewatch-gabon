"""Shared by every page of the dashboard: colours, CSS, chart theme, cached tables and small HTML pieces."""

import json
import sys
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from flarewatch import live, nightly, regional  # noqa: E402

REF, TRUTH, ALERTS, PROC, VNF = (ROOT / "data" / d for d in ("reference", "truth", "alerts", "processed", "nightfire"))
LINKEDIN = "https://www.linkedin.com/in/arthur-lesbaudy-5300b21a7"
GITHUB = "https://github.com/Arthur0349/flarewatch-gabon"
DOCS = GITHUB + "/blob/main/docs/"

# ---------------------------------------------------------------- design tokens
NIGHT, DEEP, LINE = "#000000", "#101010", "#2A2A2A"
MIST, TEXT = "#A6A6A6", "#F2F2F2"
EMBER, FLAME, GLOW, WHITEHOT = "#C2410C", "#FF8A3D", "#FFC56B", "#FFF1D6"
SLATE, ALARM, VERIFIED, SKY = "#8A8A8A", "#FF4D6D", "#5FD3A7", "#6FA8DC"
MARK, BLUE = "#E8702A", "#3987E5"  # the two data colours; told apart with colour-blind vision on black
STATE_TONE = {"normal": FLAME, "too faint": EMBER, "cloudy": SLATE, "warming up": SKY, "alarm": ALARM}
REVIEW_TONE = {
    "confirmed": VERIFIED,
    "corroborated": "#9AD9C0",
    "partial": GLOW,
    "pending": MIST,
    "unexplained": SLATE,
    "false_alarm": ALARM,
    "observation_artifact": SLATE,
}

FONTS = [
    ("Barlow", "Barlow-Regular", 400),
    ("Barlow", "Barlow-Medium", 500),
    ("Barlow", "Barlow-SemiBold", 600),
    ("Barlow Semi Condensed", "BarlowSemiCondensed-Medium", 500),
    ("Barlow Semi Condensed", "BarlowSemiCondensed-SemiBold", 600),
    ("Barlow Semi Condensed", "BarlowSemiCondensed-Bold", 700),
]
FACES = "\n".join(
    f"@font-face {{ font-family:'{fam}'; src:url('app/static/fonts/{file}.ttf') format('truetype'); font-weight:{w}; font-display:swap; }}" for fam, file, w in FONTS
)

CSS = f"""
<style>
/* Barlow, SIL Open Font License (app/static/fonts/OFL.txt), served by the app itself */
{FACES}
:root {{ --night:{NIGHT}; --deep:{DEEP}; --line:{LINE}; --mist:{MIST}; --text:{TEXT};
        --ember:{EMBER}; --flame:{FLAME}; --glow:{GLOW}; --whitehot:{WHITEHOT}; --alarm:{ALARM}; }}
.stApp, .stApp p, .stApp div, .stApp label, .stApp li, .stApp button, .stApp input, .stApp textarea,
.stApp span:not([data-testid="stIconMaterial"]) {{ font-family: 'Barlow', 'Helvetica Neue', Arial, sans-serif; }}
.stApp {{ background: radial-gradient(1100px 460px at 85% -12%, rgba(255,138,61,.07) 0%, var(--night) 62%) fixed; }}
h1, h2, h3, h4 {{ font-family: 'Barlow Semi Condensed', 'Arial Narrow', sans-serif !important; letter-spacing: .01em; }}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 4.4rem; max-width: 1480px; }}

.brand {{ display:flex; align-items:center; gap:.6rem; margin:.2rem 0 .4rem; }}
.brand .mark {{ width:30px; height:30px; border-radius:50%;
   background: radial-gradient(circle at 50% 60%, var(--whitehot) 0 18%, var(--glow) 30%, var(--flame) 52%, rgba(194,65,12,0) 72%); }}
.brand .name {{ font-family:'Barlow Semi Condensed', 'Arial Narrow', sans-serif; font-weight:700; font-size:1.45rem; color: var(--text); }}

/* header */
.hero {{ display:flex; justify-content:space-between; align-items:flex-end; gap:2rem; flex-wrap:wrap;
         border-bottom:1px solid var(--line); padding-bottom:1rem; margin-bottom:1.2rem; }}
.hero h1 {{ font-size:2.6rem; line-height:1; margin:0; font-weight:700; color: var(--text); }}
.hero .sub {{ color: var(--mist); font-size:1.05rem; margin-top:.45rem; max-width:62ch; }}
.fresh {{ display:flex; gap:.5rem; flex-wrap:wrap; }}
.chip {{ border:1px solid var(--line); border-radius:999px; padding:.25rem .75rem; font-size:.85rem;
         color: var(--mist); background: rgba(20,20,20,.8); white-space:nowrap; }}
.chip b {{ color: var(--text); font-weight:600; }}
.chip.live b {{ color: var(--glow); }}

/* the field board: the one bold element */
.board-head {{ display:flex; justify-content:space-between; align-items:baseline; margin: .2rem 0 .6rem; }}
.board-head .bh {{ font-family:'Barlow Semi Condensed', 'Arial Narrow', sans-serif; font-weight:700; font-size:1.45rem;
    color: var(--text); }}
.board-head span {{ color: var(--mist); font-size:.9rem; }}
.board {{ display:grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap:.7rem; margin-bottom:1.2rem; }}
@media (max-width: 1100px) {{ .board {{ grid-template-columns: repeat(3, minmax(0,1fr)); }} }}
@media (max-width: 640px) {{ .board {{ grid-template-columns: repeat(2, minmax(0,1fr)); }} }}
.tile {{ position:relative; background: linear-gradient(180deg, #121212, #0A0A0A); border:1px solid var(--line);
         border-radius:10px; padding: .9rem .9rem .8rem; overflow:hidden; }}
.tile.sel {{ border-color: var(--flame); box-shadow: inset 0 0 0 1px var(--flame); }}
.lamp {{ width:44px; height:44px; border-radius:50%; margin-bottom:.55rem;
         background: radial-gradient(circle at 50% 55%, var(--core) 0 16%, var(--tone) 46%, rgba(0,0,0,0) 72%);
         box-shadow: 0 0 calc(30px * var(--k)) calc(6px * var(--k)) var(--tone); opacity: calc(.45 + .55 * var(--k)); }}
.tile.alarm .lamp {{ animation: pulse 1.6s ease-in-out infinite; }}
@keyframes pulse {{ 50% {{ box-shadow: 0 0 34px 12px var(--alarm); }} }}
@media (prefers-reduced-motion: reduce) {{ .tile.alarm .lamp {{ animation:none; }} }}
.tname {{ font-family:'Barlow Semi Condensed', 'Arial Narrow', sans-serif; font-weight:700; font-size:1.25rem; color:var(--text); line-height:1.05; }}
.tstate {{ font-weight:600; font-size:.88rem; margin-top:.15rem; line-height:1.2; }}
.tmeta {{ color: var(--mist); font-size:.8rem; margin-top:.35rem; line-height:1.3; }}
.tbar {{ height:4px; background:#1C1C1C; border-radius:2px; margin-top:.5rem; overflow:hidden; }}
.tbar span {{ display:block; height:100%; background: linear-gradient(90deg, var(--ember), var(--glow)); }}
.v2 {{ margin-top:.55rem; padding-top:.45rem; border-top:1px dashed var(--line); font-size:.78rem; color:var(--mist); }}
.v2 b {{ font-weight:600; }}

/* choices: pills and page links */
button[data-variant="pills"] {{ border-radius:6px; border:1px solid var(--line); background:#141414; color:var(--text); }}
button[data-variant="pills"][data-selected="true"] {{ background:var(--flame); border-color:var(--glow); color:#1b0d03; }}

/* panels */
.panel {{ background: rgba(18,18,18,.85); border:1px solid var(--line); border-radius:10px; padding:1rem 1.1rem; }}
.panel h4 {{ margin:.1rem 0 .5rem; font-size:1.15rem; }}
.kv {{ display:grid; grid-template-columns: 9.5rem 1fr; gap:.35rem .9rem; font-size:.93rem; }}
.kv div:nth-child(odd) {{ color: var(--mist); }}
.badge {{ display:inline-block; padding:.08rem .55rem; border-radius:5px; font-size:.8rem; font-weight:600;
          border:1px solid currentColor; }}
.stat {{ font-family:'Barlow Semi Condensed', 'Arial Narrow', sans-serif; font-weight:700; font-size:2.1rem; line-height:1; color:var(--text); }}
.stat-l {{ color: var(--mist); font-size:.86rem; margin-top:.3rem; }}
.legend {{ display:flex; gap:1.2rem; flex-wrap:wrap; font-size:.86rem; color:var(--mist); margin:.5rem 0 .2rem; }}
.legend i {{ display:inline-block; width:11px; height:11px; border-radius:50%; margin-right:.4rem; vertical-align:-1px; }}
.progress {{ height:8px; background:#1C1C1C; border-radius:4px; overflow:hidden; border:1px solid var(--line); }}
.progress span {{ display:block; height:100%; background: linear-gradient(90deg, var(--ember), var(--flame)); }}
.ctitle {{ font-family:'Barlow Semi Condensed', 'Arial Narrow', sans-serif; font-weight:600; font-size:1.02rem;
    color: var(--text); margin: 1.2rem 0 -.2rem; }}
table.src {{ width:100%; border-collapse:collapse; font-size:.93rem; margin-bottom:.6rem; }}
table.src th {{ text-align:left; color:var(--mist); font-weight:500; border-bottom:1px solid var(--line); padding:.45rem .6rem; }}
table.src td {{ border-bottom:1px solid #1E1E1E; padding:.6rem .6rem; vertical-align:top; color:var(--text); }}
table.src td .note {{ font-size:.82rem; }}
.author {{ margin-top:2.2rem; padding-top:1rem; border-top:1px solid var(--line); color:var(--mist); font-size:.88rem;
    line-height:1.6; }}
.author b {{ color: var(--text); font-weight:600; }}
.author a {{ margin-right:1rem; text-decoration:none; }}
.about {{ display:flex; gap:2rem; align-items:baseline; flex-wrap:wrap; margin-bottom:1.4rem; }}
.about .who {{ font-family:'Barlow Semi Condensed', 'Arial Narrow', sans-serif; font-weight:700; font-size:1.35rem;
    color: var(--text); }}
.about .what {{ color: var(--mist); max-width:70ch; line-height:1.5; }}
.about a {{ margin-right:1rem; text-decoration:none; font-weight:600; }}
.cards {{ display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap:.7rem; margin:.2rem 0 1.1rem; }}
.cards.three {{ grid-template-columns: repeat(3, minmax(0,1fr)); }}
@media (max-width: 1000px) {{ .cards, .cards.three {{ grid-template-columns: repeat(2, minmax(0,1fr)); }} }}
@media (max-width: 560px) {{ .cards.tests, .cards.three {{ grid-template-columns: 1fr; }}
  .hero h1 {{ font-size:2rem; }} .stat {{ font-size:1.6rem; }} .kv {{ grid-template-columns: 1fr; gap:.1rem; }}
  .kv div:nth-child(even) {{ margin-bottom:.45rem; }} .scroll {{ overflow-x:auto; }} .scroll table {{ min-width:560px; }} }}
.verdict {{ font-weight:600; font-size:.95rem; margin:.3rem 0 .5rem; }}
.pagehead {{ margin:.2rem 0 1rem; }}
.pagehead h1 {{ font-size:2rem; margin:0; padding:0; font-weight:700; color: var(--text); }}
.pagehead > div:last-child {{ color: var(--mist); max-width:75ch; margin-top:.3rem; line-height:1.5; }}
.note {{ color: var(--mist); font-size:.88rem; line-height:1.45; }}
a {{ color: var(--glow) !important; }}
[data-testid="stDataFrame"] {{ border:1px solid var(--line); border-radius:8px; }}
</style>
"""


@alt.theme.register("flarewatch", enable=True)
def chart_theme():
    return {
        "config": {
            "background": "transparent",
            "view": {"stroke": None},
            "padding": {"top": 10, "left": 4, "right": 8, "bottom": 4},
            "font": "Barlow, Helvetica Neue, Arial, sans-serif",
            "axis": {
                "gridColor": "#1F1F1F",
                "domainColor": LINE,
                "tickColor": LINE,
                "labelColor": MIST,
                "titleColor": MIST,
                "labelFont": "Barlow, Arial, sans-serif",
                "titleFont": "Barlow, Arial, sans-serif",
                "titleFontWeight": 500,
                "labelFontSize": 12,
                "titleFontSize": 12,
            },
            "title": {"color": TEXT, "font": "Barlow Semi Condensed, Arial Narrow, sans-serif", "fontSize": 15, "fontWeight": 600, "anchor": "start", "offset": 10},
            "axisY": {"minExtent": 56},
            "legend": {
                "labelColor": MIST,
                "titleColor": MIST,
                "labelFont": "Barlow, Arial, sans-serif",
                "titleFont": "Barlow, Arial, sans-serif",
                "labelFontSize": 12,
            },
        }
    }


# ---------------------------------------------------------------- data
@st.cache_data(show_spinner=False)
def _read(path: str, mtime: float, **kw):
    return pd.read_csv(path, **kw)


def read(path: Path, **kw) -> pd.DataFrame | None:
    """A committed CSV, or None if it does not exist yet. The modification time is part of the cache key."""
    return _read(str(path), path.stat().st_mtime, **kw) if path.exists() else None


def read_json(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


def _stamp(*paths) -> tuple:
    return tuple(p.stat().st_mtime for p in paths if p.exists())


@st.cache_data(show_spinner=False)
def _tables(stamp: tuple):
    return regional.flares(), regional.volumes(), regional.countries(), regional.live_fields(), regional.stops(), regional.output()


def tables():
    """(flares, yearly volumes, country totals, live-trial fields, documented stops, Nigerian output)."""
    return _tables(
        _stamp(
            REF / "west_africa_flares.csv",
            REF / "west_africa_volumes.csv",
            REF / "country_flaring.csv",
            REF / "live_fields.csv",
            REF / "field_stops.csv",
            TRUTH / "nigeria_output.csv",
        )
    )


@st.cache_data(show_spinner="Reading the nightly satellite history...")
def _gabon_passes(stamp: tuple):
    det, passes = live.load_history()
    return nightly.field_passes(det, passes[["pass_id", "date", "satellite"]].drop_duplicates("pass_id")), passes.groupby("date").size()


@st.cache_data(show_spinner="Reading the nightly satellite history...")
def _nigeria_passes(stamp: tuple):
    return regional.clear_passes(), regional.load()[1].groupby("date").size()


def clear_passes(country: str):
    """(one row per clear pass and field unit, satellite passes per night) from NASA FIRMS."""
    if country == "Gabon":
        return _gabon_passes(_stamp(live.DET_FILE, live.PASS_FILE))
    return _nigeria_passes(_stamp(regional.HISTORY, regional.RECENT, REF / "west_africa_flares.csv"))


def board() -> tuple[list[dict], str]:
    """Every watched field with its FIRMS state, trial fields first, and the last night covered."""
    _, _, _, lf, _, out = tables()
    g, n = read_json(ALERTS / "status.json"), read_json(ALERTS / "nigeria_status.json")
    state = {f["unit"]: f for f in (g or {"fields": []})["fields"] + (n or {"fields": []})["fields"]}
    rows = []
    for r in lf.itertuples():
        unit = r.unit if r.country == "Gabon" else r.field
        rows.append(
            {
                "name": r.field,
                "country": r.country,
                "unit": unit,
                "flare_id": r.flare_id,
                "operator": r.operator,
                "trial": True,
                **{k: v for k, v in state.get(unit, {}).items() if k not in ("field", "unit")},
            }
        )
    others = {"C01": 1367, "C03": 1354, "C19": 1319, "C13": 1317, "C09": 1345}  # unit: its main flare
    for f in (g or {"fields": []})["fields"]:
        if f["unit"] in others:
            rows.append(
                {
                    "name": {"C01": "M'Bya", "C13": "PG2", "C09": "Diga"}.get(f["unit"], f["field"]),
                    "country": "Gabon",
                    "unit": f["unit"],
                    "flare_id": others[f["unit"]],
                    "operator": "",
                    "trial": False,
                    **{k: v for k, v in f.items() if k not in ("field", "unit")},
                }
            )
    last = out.date.max()
    for r in rows:
        o = out[out.field == r["name"]]
        if r["country"] == "Nigeria" and len(o):
            o = o.iloc[-1]
            r["output"] = (
                f"No output listed since {pd.Timestamp(o.date):%b %Y}"
                if o.date < last
                else f"Output {o.date:%b %Y}: {o.kbd:.0f} kb/d" + (f", {o.share:.0%} of usual" if pd.notna(o.share) else "")
            )
    return rows, max([x["data_until"] for x in (g, n) if x], default="")


# ---------------------------------------------------------------- small pieces
def html(s: str):
    st.markdown(s, unsafe_allow_html=True)


def head(title: str, text: str):
    html(f'<div class="pagehead"><h1>{title}</h1><div>{text}</div></div>')


def cards(items, cls: str = ""):
    """items: (big value, label)."""
    html(f'<div class="cards {cls}">' + "".join(f'<div class="panel"><div class="stat">{v}</div><div class="stat-l">{t}</div></div>' for v, t in items) + "</div>")


def badge(text, tone) -> str:
    return f'<span class="badge" style="color:{tone}">{text}</span>'


def day(d) -> str:
    return f"{pd.Timestamp(d):%-d %b %Y}"


def link(url: str, text: str = "Source") -> str:
    return f'<a href="{url}" target="_blank">{text}</a>' if isinstance(url, str) and url.startswith("http") else ""


def progress(title: str, start, end, note: str) -> str:
    start, end, now = pd.Timestamp(start), pd.Timestamp(end), pd.Timestamp.now().normalize()
    total = (end - start).days
    done = int(np.clip((now - start).days, 0, total))
    where = f"starts {day(start)}" if now < start else f"day <b>{done}</b> of {total}"
    return (
        f'<div class="panel"><div style="display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap;font-size:.95rem;margin-bottom:.45rem">'
        f'<span><b>{title}</b>: {where}</span><span class="note">{note}</span></div>'
        f'<div class="progress"><span style="width:{done / total:.1%}"></span></div></div>'
    )


LEVELS = {
    "confirmed": ("Name confirmed", MARK, "The facility is visible and an independent source names it there"),
    "probable": ("Name probable", BLUE, "One published name fits, with no second source"),
    "weak": ("Name doubtful", SLATE, "The sources disagree, or nothing is visible at the point"),
    "unnamed": ("Not named", SLATE, "No source names it"),
    "platform": ("Platform without a flare", "#D2D2D2", "Seen on images, no flare detected"),
}

ATTRIBUTION = (
    "This product was made utilizing VIIRS Nightfire (VNF) nightly data produced by the Earth Observation Group, Payne Institute for "
    "Public Policy, Colorado School of Mines."
)


def footer():
    html(f"""<div class="author">Built by <b>Arthur Lesbaudy</b>.
<a href="{LINKEDIN}" target="_blank">LinkedIn</a> <a href="{GITHUB}" target="_blank">Code and data on GitHub</a><br>
Beta: the use of Nightfire data is under review with the Earth Observation Group.
{ATTRIBUTION}
Flaring volumes: World Bank, CC BY 4.0. Contains modified Copernicus Sentinel data 2024-2026.</div>""")
