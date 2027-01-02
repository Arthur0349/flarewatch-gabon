"""Flarewatch Gabon dashboard: `streamlit run app/streamlit_app.py` from the repo root.

Reads only committed files, so it runs the same locally and on Streamlit Community Cloud:
data/reference (EOG 2012-24 sites and monthly data, field matches, site checks, events), data/truth (reported
production), data/processed (rule-v1's nightly FIRMS history) and data/alerts (alarm log, reviews, status,
Nightfire coverage counts). Licensed Nightfire nightly data are never read here: when the local rule-v2 status
file exists (data/raw/vnf, not committed) its field states are shown, otherwise that row is hidden.
"""
import importlib
import json
import sys
from datetime import date
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from flarewatch import eog_monthly, fields, firms, live, nightly, prospective  # noqa: E402

# Streamlit reruns only this file on a code change; modules under src/ stay cached in memory, so a push that
# changes both would mix new app code with old package code. Reload them each run.
for _m in (eog_monthly, fields, firms, nightly, live, prospective):
    importlib.reload(_m)

REF, TRUTH, ALERTS = ROOT / "data" / "reference", ROOT / "data" / "truth", ROOT / "data" / "alerts"
V2_STATUS = ROOT / "data" / "raw" / "vnf" / "rule_v2_status.json"
LINKEDIN = "https://www.linkedin.com/in/arthur-lesbaudy-5300b21a7"
GITHUB = "https://github.com/Arthur0349/flarewatch-gabon"

# ---------------------------------------------------------------- design tokens
NIGHT, DEEP, LINE = "#000000", "#101010", "#2A2A2A"
MIST, TEXT = "#A6A6A6", "#F2F2F2"
EMBER, FLAME, GLOW, WHITEHOT = "#C2410C", "#FF8A3D", "#FFC56B", "#FFF1D6"
SLATE, ALARM, VERIFIED, SKY = "#6B6B6B", "#FF4D6D", "#5FD3A7", "#6FA8DC"
STATE_TONE = {"normal": FLAME, "too faint": EMBER, "cloudy": SLATE, "warming up": SKY, "alarm": ALARM}
REVIEW_TONE = {"confirmed": VERIFIED, "corroborated": "#9AD9C0", "partial": GLOW, "pending": MIST,
               "unexplained": SLATE, "false_alarm": ALARM, "observation_artifact": SLATE}

st.set_page_config(page_title="Flarewatch Gabon", page_icon=":material/local_fire_department:", layout="wide",
                   initial_sidebar_state="expanded")

FONTS = [("Barlow", "Barlow-Regular", 400), ("Barlow", "Barlow-Medium", 500), ("Barlow", "Barlow-SemiBold", 600),
         ("Barlow Semi Condensed", "BarlowSemiCondensed-Medium", 500),
         ("Barlow Semi Condensed", "BarlowSemiCondensed-SemiBold", 600),
         ("Barlow Semi Condensed", "BarlowSemiCondensed-Bold", 700)]
FACES = "\n".join(f"@font-face {{ font-family:'{fam}'; src:url('app/static/fonts/{file}.ttf') format('truetype'); "
                   f"font-weight:{w}; font-display:swap; }}" for fam, file, w in FONTS)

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
.block-container {{ padding-top: 1.6rem; max-width: 1480px; }}

/* sidebar: the control panel */
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, #0B0B0B 0%, #000000 100%);
                             border-right: 1px solid var(--line); }}
[data-testid="stSidebar"] .ctl-title {{ font-family:'Barlow Semi Condensed', 'Arial Narrow', sans-serif; font-weight:600; font-size:1.02rem;
    color: var(--glow); margin: 1.1rem 0 .35rem; }}
[data-testid="stSidebar"] .ctl-help {{ color: var(--mist); font-size:.82rem; margin:-.2rem 0 .5rem; line-height:1.35; }}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {{ color: var(--text); font-weight:500; }}
[data-testid="stSidebar"] button[data-variant="pills"] {{
    border-radius: 6px; border: 1px solid var(--line); background: #141414; color: var(--text);
    font-family:'Barlow Semi Condensed', 'Arial Narrow', sans-serif; font-weight:600; font-size:.95rem; padding: .25rem .7rem; }}
[data-testid="stSidebar"] button[data-variant="pills"][data-selected="true"] {{ background: var(--flame); border-color: var(--glow);
    color: #1b0d03; box-shadow: 0 0 14px rgba(255,138,61,.45); }}
[data-testid="stSidebar"] button[data-variant="pills"]:hover {{ border-color: var(--flame); color: var(--glow); }}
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
.board {{ display:grid; grid-template-columns: repeat(7, minmax(0,1fr)); gap:.7rem; margin-bottom:1.4rem; }}
@media (max-width: 1100px) {{ .board {{ grid-template-columns: repeat(4, minmax(0,1fr)); }} }}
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

/* tabs */
[role="tablist"] {{ gap: .25rem; border-bottom: 1px solid var(--line); }}
[data-testid="stTab"] {{ padding: .5rem 1rem .45rem; border-radius: 8px 8px 0 0; }}
[data-testid="stTab"] p {{ font-family:'Barlow Semi Condensed', 'Arial Narrow', sans-serif !important; font-weight:600;
    font-size:1.08rem; color: var(--mist); }}
[data-testid="stTab"]:hover p {{ color: var(--glow); }}
[data-testid="stTab"][aria-selected="true"] {{ background: #141414; box-shadow: inset 0 -3px 0 var(--flame); }}
[data-testid="stTab"][aria-selected="true"] p {{ color: var(--text); }}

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
.note {{ color: var(--mist); font-size:.88rem; line-height:1.45; }}
a {{ color: var(--glow) !important; }}
[data-testid="stDataFrame"] {{ border:1px solid var(--line); border-radius:8px; }}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


@alt.theme.register("flarewatch", enable=True)
def chart_theme():
    return {"config": {
        "background": "transparent", "view": {"stroke": None}, "padding": {"top": 10, "left": 4, "right": 8, "bottom": 4},
        "font": "Barlow, Helvetica Neue, Arial, sans-serif",
        "axis": {"gridColor": "#1F1F1F", "domainColor": LINE, "tickColor": LINE, "labelColor": MIST,
                 "titleColor": MIST, "labelFont": "Barlow, Arial, sans-serif", "titleFont": "Barlow, Arial, sans-serif", "titleFontWeight": 500,
                 "labelFontSize": 12, "titleFontSize": 12},
        "title": {"color": TEXT, "font": "Barlow Semi Condensed, Arial Narrow, sans-serif", "fontSize": 15, "fontWeight": 600, "anchor": "start",
                  "offset": 10},
        "axisY": {"minExtent": 56},
        "legend": {"labelColor": MIST, "titleColor": MIST, "labelFont": "Barlow, Arial, sans-serif",
                   "titleFont": "Barlow, Arial, sans-serif", "labelFontSize": 12},
    }}



# ---------------------------------------------------------------- data
def _stamp() -> tuple:
    """Modification times of every committed input: part of the cache key, so a push of new data is never hidden
    by tables cached in memory from the previous version (Streamlit only watches the code)."""
    files = [p for d in (REF, TRUTH, ALERTS, ROOT / "data" / "processed") for p in sorted(d.glob("*")) if p.is_file()]
    return tuple(p.stat().st_mtime for p in files)


@st.cache_data
def load(stamp: tuple):
    sites = pd.read_csv(REF / "gabon_sites.csv")
    monthly = pd.read_csv(REF / "gabon_monthly_2012_2024.csv")
    monthly["date"] = pd.to_datetime(monthly["month"])
    matches = pd.read_csv(REF / "field_matches.csv", dtype=str)
    truth = pd.read_csv(TRUTH / "production_quarterly.csv", parse_dates=["period_start", "period_end"])
    checks = fields.site_checks()
    alerts = pd.read_csv(ALERTS / "alerts.csv", parse_dates=["first_alarm", "last_alarm"])
    review = prospective.current_status(pd.read_csv(ALERTS / "alert_review.csv"))
    status = json.loads((ALERTS / "status.json").read_text()) if (ALERTS / "status.json").exists() else None
    cov = ALERTS / "rule_v2_coverage.csv"
    coverage = pd.read_csv(cov) if cov.exists() else None
    com = ALERTS / "rule_v2_commitments.csv"
    commits = pd.read_csv(com) if com.exists() else pd.DataFrame(columns=["logged_on", "rule", "sha256"])
    return sites, monthly, matches, truth, checks, alerts, review, status, coverage, commits


@st.cache_data(show_spinner="Reading the nightly FIRMS history...")
def nightly_history(stamp: tuple):
    det, passes = live.load_history()
    cl = nightly.field_passes(det, passes[["pass_id", "date", "satellite"]].drop_duplicates("pass_id"))
    nights = passes.groupby("date").size().rename("passes")
    return cl, nights


@st.cache_data(show_spinner="Reading FIRMS detections...")
def firms_monthly(field: str, site_ids: tuple[int, ...]):
    """Raw FIRMS CSVs if present (local), else the committed monthly summary (online)."""
    try:
        d = firms.match_sites(firms.load_night())
        return firms.monthly_signal(firms.clear_pass_signal(d, list(site_ids)))
    except FileNotFoundError:
        summary = REF / "firms_monthly_fields.csv"
        if not summary.exists():
            return None
        f = pd.read_csv(summary, parse_dates=["date"])
        return f[f.field == field].reset_index(drop=True)


stamp = _stamp()
sites, monthly, matches, truth, checks, alerts, review, status, coverage, commits = load(stamp)
events = fields.events()
caught, scored = fields.score_summary()
field_sites = fields.field_sites()
site_field = {sid: f for f, ids in field_sites.items() for sid in ids}
conf = matches.set_index("field").to_dict("index")
excluded = fields.excluded_complexes()
v2 = json.loads(V2_STATUS.read_text()) if V2_STATUS.exists() else None

oil = sites[(sites.type == "upstream") & ~sites.complex.isin(excluded)].copy()
oil["field"] = oil.site_id.map(site_field).fillna("Not identified yet")
oil["bcm"] = oil.bcm_total.round(3)
extra = fields.extra_sites()
extra["field"] = extra.site_id.map(site_field).fillna("Not identified yet")


def site_status(field: str) -> str:
    """named: field known; facility: confirmed oil facility, field unknown; unchecked: not looked at yet."""
    r = conf.get(field)
    if r is None:
        return "unchecked"
    if r.get("attribution_confidence") in ("high", "medium"):
        return "named"
    return "facility" if r.get("facility_confidence") in ("high", "medium") else "unchecked"


def unit_of(field: str):
    r = conf.get(field)
    return None if r is None else r["complex"]


def fmt_day(d) -> str:
    return pd.Timestamp(d).strftime("%-d %b %Y")


# ---------------------------------------------------------------- sidebar: the control panel
labelled = matches.dropna(subset=["label"])
order = [n for n in nightly.NAMES.values()]
pick_labels = sorted(labelled.label, key=lambda x: (next((i for i, n in enumerate(order) if x.startswith(n)), 99), x))
label_to_field = dict(zip(labelled.label, labelled.field))

with st.sidebar:
    st.markdown('<div class="brand"><div class="mark"></div><div class="name">Flarewatch</div></div>',
                unsafe_allow_html=True)
    st.markdown('<div class="ctl-help">Gas flares seen from orbit, read as signals of what Gabon\'s oil fields '
                'are doing.</div>', unsafe_allow_html=True)

    st.markdown('<div class="ctl-title">Field</div>', unsafe_allow_html=True)
    st.markdown('<div class="ctl-help">Opens its file in the Field tab and rings it on the board.</div>',
                unsafe_allow_html=True)
    picked = st.pills("Field", pick_labels, default="Dussafu", key="field_pill", label_visibility="collapsed")
    other = sorted(f for f in field_sites if f not in set(labelled.field))
    more = st.selectbox("Other identified sites", ["None"] + other, index=0)
    field = more if more != "None" else label_to_field.get(picked or "Dussafu", label_to_field["Dussafu"])

    st.markdown('<div class="ctl-title">Period</div>', unsafe_allow_html=True)
    y0, y1 = st.select_slider("Years shown on the field charts", options=list(range(2012, 2028)),
                              value=(2012, 2027), label_visibility="visible")
    nights_back = st.select_slider("Night strip length", options=[30, 60, 90, 120, 180, 365], value=120,
                                   format_func=lambda n: f"{n} nights")

    st.markdown('<div class="ctl-title">Map layers</div>', unsafe_allow_html=True)
    show = {"named": st.toggle("Fields named", True), "facility": st.toggle("Facilities, field not named", True),
            "unchecked": st.toggle("Sites not checked yet", True), "platform": st.toggle("Flameless platforms", False)}
    show_labels = st.toggle("Field names on the map", True)

    st.markdown('<div class="ctl-title">Alarm log</div>', unsafe_allow_html=True)
    log_scope = st.segmented_control("Alarms shown", ["Live test only", "Full history"], default="Full history",
                                     label_visibility="collapsed")

    st.markdown(f"""<div class="author">Built by <b>Arthur Lesbaudy</b><br>
<a href="{LINKEDIN}" target="_blank">LinkedIn</a><a href="{GITHUB}" target="_blank">Code on GitHub</a></div>""",
                unsafe_allow_html=True)

# ---------------------------------------------------------------- header
data_until = status["data_until"] if status else None
nf_until = None
if coverage is not None and len(coverage):
    nf_until = coverage.month.max()
chips = []
if data_until:
    chips.append(f'<span class="chip live">FIRMS nightly to <b>{fmt_day(data_until)}</b></span>')
if v2:
    chips.append(f'<span class="chip live">Nightfire to <b>{fmt_day(v2["data_until"])}</b></span>')
elif nf_until:
    chips.append(f'<span class="chip">Nightfire collected to <b>{pd.Timestamp(nf_until).strftime("%b %Y")}</b></span>')
chips.append('<span class="chip">Frozen rules <b>rule-v1</b> and <b>rule-v2</b></span>')
st.markdown(f"""
<div class="hero">
  <div><h1>Flarewatch Gabon</h1>
  <div class="sub">Satellite watch on the gas flares of Gabon's oil fields. Built to catch start-ups, shutdowns and
  long stops, sometimes before the operator reports them. It does not measure production levels.</div></div>
  <div class="fresh">{''.join(chips)}</div>
</div>""", unsafe_allow_html=True)

# ---------------------------------------------------------------- field board (rule-v1 live status)
STATE_TEXT = {"normal": "Flaring", "too faint": "Too faint to judge", "cloudy": "Clouded out",
              "warming up": "Warming up"}
sel_unit = unit_of(field)
if status:
    v2_by_unit = {f["unit"]: f for f in v2["fields"]} if v2 else {}
    tiles = []
    for f in status["fields"]:
        st_key = "alarm" if f["state"].startswith("alarm") else f["state"]
        tone = STATE_TONE.get(st_key, SLATE)
        share = f["seen_28d"] / f["clear_passes_28d"] if f["clear_passes_28d"] else 0
        k = 0.15 if st_key == "cloudy" else max(0.2, min(1.0, share * 1.4))
        label = f["state"].replace("alarm: ", "Alarm: ").capitalize() if st_key == "alarm" else STATE_TEXT.get(st_key, f["state"])
        core = WHITEHOT if st_key in ("normal", "alarm") else GLOW if st_key == "too faint" else "#CFCFCF"
        v2_html = ""
        if f["unit"] in v2_by_unit:
            s2 = v2_by_unit[f["unit"]]
            s2k = "alarm" if s2["state"].startswith("alarm") else s2["state"]
            v2_html = (f'<div class="v2">Nightfire: <b style="color:{STATE_TONE.get(s2k, MIST)}">'
                       f'{STATE_TEXT.get(s2k, s2["state"])}</b>, seen {s2["seen_28d"]} of {s2["clear_passes_28d"]}</div>')
        tiles.append(f"""
<div class="tile {st_key.replace(' ', '-')}{' sel' if f['unit'] == sel_unit else ''}" style="--tone:{tone};--core:{core};--k:{k:.2f}">
  <div class="lamp"></div>
  <div class="tname">{prospective.UNIT_NAMES.get(f['unit'], f['field'])}</div>
  <div class="tstate" style="color:{tone}">{label}</div>
  <div class="tmeta">Seen on {f['seen_28d']} of {f['clear_passes_28d']} clear passes, last 28 days</div>
  <div class="tbar"><span style="width:{share * 100:.0f}%"></span></div>{v2_html}
</div>""")
    st.markdown(f"""
<div class="board-head"><div class="bh">Field board</div>
<span>rule-v1 on NASA FIRMS, run daily{' and rule-v2 on Nightfire, run after each download' if v2 else ''}.
Data to {fmt_day(status['data_until'])}.</span></div>
<div class="board">{''.join(tiles)}</div>""", unsafe_allow_html=True)

tab_map, tab_field, tab_log, tab_record, tab_data, tab_method = st.tabs(
    ["Map", "Field file", "Alarm log", "Track record", "Data and coverage", "Method"])

# ---------------------------------------------------------------- map
with tab_map:
    COLORS = {"named": [255, 138, 61, 235], "facility": [111, 168, 220, 215], "unchecked": [120, 120, 120, 170],
              "platform": [210, 210, 210, 130]}
    oil["status"] = oil.field.map(site_status)
    oil["radius"] = np.sqrt(oil.bcm_total.clip(lower=0)) * 9000 + 900
    oil["history"] = oil.bcm.map(lambda b: f"Flared 2012-2024: {b} bcm")
    oil["name"] = "Site " + oil.site_id.astype(str) + " (" + oil.complex + ")"
    ex = extra.copy()
    ex["status"] = np.where(ex.flare_seen == "yes", ex.field.map(site_status), "platform")
    ex["radius"] = np.where(ex.flare_seen == "yes", 1400, 600)
    ex["history"] = np.where(ex.flare_seen == "yes", "Not in the EOG 2012-24 catalog: " + ex.found_by,
                             "Platform, no flare seen (" + ex.found_by + ")")
    ex["name"] = "New site " + ex.site_id.astype(str) + " (" + ex.complex + ")"
    pts = pd.concat([oil[["lat", "lon", "radius", "status", "field", "name", "history"]],
                     ex[["lat", "lon", "radius", "status", "field", "name", "history"]]], ignore_index=True)
    pts = pts[pts.status.map(show)]
    pts["color"] = pts.status.map(COLORS)
    pts["state"] = pts.status.map({"named": "Field named", "facility": "Oil facility confirmed, field not named yet",
                                   "unchecked": "Not checked yet", "platform": "Offshore platform"})
    sel_pts = pts[pts.field == field]

    flaring = pd.concat([oil[["field"]], extra.loc[extra.flare_seen == "yes", ["field"]]])
    fstat = flaring.drop_duplicates().field.map(site_status)  # distinct fields, not site records
    n_named = flaring.field[flaring.field.map(site_status) == "named"].str.split().str[0].nunique()  # Etame, Rabi: one each
    s1, s2, s3, s4 = st.columns(4)
    for col, v, lab_ in ((s1, len(flaring), "oil flare sites tracked"),
                      (s2, n_named, "fields or facilities named"),
                      (s3, int((fstat == "facility").sum()), "facilities confirmed, field not named yet"),
                      (s4, f"{oil.bcm_total.sum():.1f} bcm", "gas flared, 2012 to May 2024")):
        col.markdown(f'<div class="panel"><div class="stat">{v}</div><div class="stat-l">{lab_}</div></div>',
                     unsafe_allow_html=True)
    st.markdown("<div style='height:.8rem'></div>", unsafe_allow_html=True)

    lab = labelled.copy()
    lab["lat"] = pd.to_numeric(lab.lat, errors="coerce")
    lab["lon"] = pd.to_numeric(lab.lon, errors="coerce")
    labels = lab.dropna(subset=["lat", "lon"])[["label", "lat", "lon"]]
    layers = [pdk.Layer("ScatterplotLayer", pts, get_position="[lon, lat]", get_radius="radius",
                        get_fill_color="color", pickable=True, stroked=True,
                        get_line_color=[255, 241, 214, 70], line_width_min_pixels=1),
              pdk.Layer("ScatterplotLayer", sel_pts, get_position="[lon, lat]", get_radius="radius * 1.9 + 2500",
                        filled=False, stroked=True, get_line_color=[255, 197, 107, 240], line_width_min_pixels=2)]
    if show_labels:
        layers.append(pdk.Layer("TextLayer", labels, get_position="[lon, lat]", get_text="label", get_size=14,
                                get_text_anchor="'start'", get_alignment_baseline="'center'",
                                get_color=[232, 238, 244, 235], get_pixel_offset=[14, 0], font_family="Barlow"))
    st.pydeck_chart(pdk.Deck(map_style=pdk.map_styles.CARTO_DARK, layers=layers,
                             initial_view_state=pdk.ViewState(latitude=-2.1, longitude=10.0, zoom=6.3),
                             tooltip={"text": "{name}\n{field}\n{state}\n{history}"}), height=640)
    st.markdown(f"""<div class="legend">
<span><i style="background:{FLAME}"></i>Field named</span>
<span><i style="background:{SKY}"></i>Oil facility confirmed, field not named yet</span>
<span><i style="background:{SLATE}"></i>Not checked yet</span>
<span><i style="background:#D2D2D2"></i>Platform, no flare seen</span>
<span><i style="background:transparent;border:2px solid {GLOW}"></i>Selected field</span></div>
<div class="note">Circle size: gas flared 2012-2024 (fixed size for sites found since). The SOGARA refinery is left
off: its flare follows refining, not field output. Sites found since 2024 were located with VIIRS Nightfire (VNF)
nightly data produced by the Earth Observation Group, Payne Institute for Public Policy, Colorado School of Mines,
and checked on Sentinel-2 or Google imagery. A name is a match between a flare and a published position or map label,
not a confirmation by the operator: each field file gives its evidence, source and confidence. Position references:
MarineLink, ShipNext, GEM (CC BY 4.0), OpenStreetMap (ODbL) and Wikimapia (CC BY-SA). Contains modified Copernicus
Sentinel data 2024-2026.</div>""", unsafe_allow_html=True)

# ---------------------------------------------------------------- field file
with tab_field:
    ids = field_sites[field]
    row = matches[matches.field == field].iloc[0]
    unit = unit_of(field)
    key = field.split(" ")[0]
    chk = checks[checks.complex == row["complex"]]
    conf_tone = {"high": VERIFIED, "medium": GLOW, "low": EMBER, "unknown": SLATE}

    def badge(v):
        return f'<span class="badge" style="color:{conf_tone.get(v, MIST)}">{v}</span>'

    title = row["label"] if isinstance(row.get("label"), str) else field
    c1, c2 = st.columns([5, 7], gap="large")
    with c1:
        last_check = (f"{chk.status.iloc[0]}, on imagery {fmt_day(chk.checked_on.iloc[0])}" if len(chk)
                      else "not part of the 4-5 Dec 2026 check")
        st.markdown(f"""<div class="panel"><h4>{title}</h4><div class="kv">
<div>Operator</div><div>{row['operator']}</div>
<div>Facility</div><div>{badge(row['facility_confidence'])}</div>
<div>Attribution</div><div>{badge(row['attribution_confidence'])}</div>
<div>Complex</div><div>{row['complex']} ({len(ids)} site{'s' if len(ids) > 1 else ''})</div>
<div>Imagery check</div><div>{last_check}</div>
<div>Next check</div><div>{row['next_check'] if isinstance(row.get('next_check'), str) and row['next_check'] else 'None planned'}</div>
</div></div>""", unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div class="panel"><h4>Evidence</h4><div class="note" style="color:{TEXT}">{row["evidence"]}</div>'
                    + (f'<div class="note" style="margin-top:.6rem">{chk.evidence.iloc[0]}</div>' if len(chk) else "")
                    + "</div>", unsafe_allow_html=True)

    st.markdown("<div style='height:1.1rem'></div>", unsafe_allow_html=True)
    shared = [f for f in matches.field if f != field and unit_of(f) == unit]
    if shared:
        st.markdown(f'<div class="note" style="margin-bottom:.6rem">The night strip below follows the whole complex '
                    f'{unit}, which this site shares with: {"; ".join(shared)}.</div>', unsafe_allow_html=True)
    # night strip: the last N nights from rule-v1's own clear-pass judgement
    cl, nights = nightly_history(stamp)
    if unit in set(cl.unit):
        end = cl.date.max()
        start = end - pd.Timedelta(days=nights_back - 1)
        g = cl[(cl.unit == unit) & (cl.date >= start)].groupby("date").detected.agg(["any", "size"])
        days = pd.DataFrame(index=pd.date_range(start, end))
        days["seen"] = g["any"]
        days["passes"] = nights.reindex(days.index).fillna(0)
        days["view"] = np.select([days.seen.eq(True), days.seen.eq(False), days.passes > 0],
                                 ["Flare seen", "Clear view, no flare", "Clouded out"], "No satellite pass")
        days = days.reset_index(names="date")
        days["next"] = days.date + pd.Timedelta(days=1)
        days["row"] = "night"
        eps_f = alerts[alerts.unit == unit]
        eps_f = eps_f[(eps_f.last_alarm >= start)]
        strip = alt.Chart(days).mark_rect(cornerRadius=1.5, stroke=NIGHT, strokeWidth=1, height=22).encode(
            x=alt.X("date:T", title=None, axis=alt.Axis(format="%-d %b", labelAngle=0, tickCount=8, grid=False, offset=6,
                                                       domain=False, ticks=False)),
            x2="next:T",
            color=alt.Color("view:N", title=None, legend=None,
                            scale=alt.Scale(domain=["Flare seen", "Clear view, no flare", "Clouded out", "No satellite pass"],
                                            range=[FLAME, "#4A4A4A", "#222222", "#0E0E0E"])),
            tooltip=[alt.Tooltip("date:T", format="%-d %b %Y"), "view:N"])
        layers_s = [strip]
        if len(eps_f):
            layers_s.append(alt.Chart(eps_f).mark_rule(color=ALARM, strokeWidth=2).encode(
                x="first_alarm:T", tooltip=["kind:N", alt.Tooltip("first_alarm:T", format="%-d %b %Y")]))
        st.markdown(f"<div class='ctitle'>Last {nights_back} nights on NASA FIRMS</div>", unsafe_allow_html=True)
        st.altair_chart(alt.layer(*layers_s).properties(height=58), width="stretch", theme=None)
        st.markdown(f"""<div class="legend"><span><i style="background:{FLAME};border-radius:2px"></i>Flare seen</span>
<span><i style="background:#4A4A4A;border-radius:2px"></i>Clear view, no flare</span>
<span><i style="background:#222222;border-radius:2px"></i>Clouded out</span>
<span><i style="background:#0E0E0E;border:1px solid {LINE};border-radius:2px"></i>No satellite pass</span>
<span><i style="background:{ALARM};border-radius:1px;width:3px"></i>rule-v1 alarm</span></div>""", unsafe_allow_html=True)
    else:
        st.markdown('<div class="note">No nightly FIRMS series for this site: rule-v1 does not watch it as a unit of '
                    'its own (sites found since 2024 are followed with Nightfire).</div>', unsafe_allow_html=True)

    eog = (monthly[monthly.site_id.isin(ids) & (monthly.clear_obs >= 2)]
           .groupby("date").mean_rh_mw.sum().reset_index(name="heat"))
    fr = firms_monthly(field, tuple(ids))
    t = truth[truth.field.str.startswith(key)].copy()
    t["bopd"] = t.gross_bopd.fillna(t.value)
    x_dom = [pd.Timestamp(f"{y0}-01-01"), pd.Timestamp(f"{y1}-12-31")]
    x = alt.X("date:T", scale=alt.Scale(domain=x_dom), axis=alt.Axis(format="%Y", tickCount="year", title=None))
    ev = events.loc[(events.field == key) & events.label.notna(), ["date", "label"]].rename(columns={"label": "event"})
    ev = ev[(ev.date >= x_dom[0]) & (ev.date <= x_dom[1])]
    rules = alt.Chart(ev).mark_rule(color=GLOW, strokeDash=[4, 3], opacity=.8).encode(x=x, tooltip=["event"])
    ev["row"] = np.arange(len(ev)) % 2 * 14 + 4  # alternate label heights so neighbouring events stay readable
    rule_text = alt.Chart(ev).mark_text(color=GLOW, align="left", dx=4, fontSize=11, baseline="top").encode(
        x=x, y=alt.Y("row:Q", scale=None), text="event")
    eog = eog[(eog.date >= x_dom[0]) & (eog.date <= x_dom[1])]
    area = alt.Chart(eog).mark_area(line={"color": FLAME, "strokeWidth": 1.6}, color=alt.Gradient(
        gradient="linear", stops=[alt.GradientStop(color="rgba(255,138,61,0.45)", offset=0),
                                  alt.GradientStop(color="rgba(255,138,61,0)", offset=1)], x1=1, x2=1, y1=0, y2=1)
    ).encode(x=x, y=alt.Y("heat:Q", title="MW"), tooltip=[alt.Tooltip("date:T", format="%b %Y"), alt.Tooltip("heat:Q", format=".1f")])
    panels = [("Flare heat, Earth Observation Group monthly data (2012 to May 2024)",
               alt.layer(area, rules, rule_text).properties(height=220))]
    if fr is not None and len(fr):
        fr = fr[(fr.date >= x_dom[0]) & (fr.date <= x_dom[1])]
        if len(fr):
            fr_chart = alt.Chart(fr).mark_line(color=SKY, strokeWidth=1.6, point=alt.OverlayMarkDef(size=14, color=SKY)).encode(
                x=x, y=alt.Y("heat:Q", title="MW per clear pass"),
                tooltip=[alt.Tooltip("date:T", format="%b %Y"), alt.Tooltip("heat:Q", format=".2f"), "passes:Q"])
            panels.append(("Flare heat, NASA FIRMS (June 2024 onwards): another product, not on the same scale",
                           alt.layer(fr_chart, rules).properties(height=140)))
    if len(t):
        prod = alt.Chart(t).mark_rule(color=TEXT, strokeWidth=4, opacity=.85).encode(
            x=alt.X("period_start:T", scale=alt.Scale(domain=x_dom), axis=alt.Axis(format="%Y", title=None)),
            x2="period_end:T", y=alt.Y("bopd:Q", title="Barrels per day", scale=alt.Scale(zero=False)),
            tooltip=[alt.Tooltip("period_start:T", format="%b %Y"), alt.Tooltip("bopd:Q", format=",.0f"), "basis:N"])
        panels.append(("Reported production, barrels per day (operator reports)", alt.layer(prod, rules).properties(height=160)))
    for ptitle, panel in panels:
        st.markdown(f"<div class='ctitle'>{ptitle}</div>", unsafe_allow_html=True)
        st.altair_chart(panel, width="stretch", theme=None)
    if not len(t):
        st.markdown('<div class="note">No public field-level production for this site: tracked by flare activity '
                    'only.</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------- alarm log
with tab_log:
    START, END = pd.Timestamp(prospective.WINDOW[0]), pd.Timestamp(prospective.WINDOW[1])
    today = pd.Timestamp(date.today())
    done = max(0, min((today - START).days, (END - START).days))
    live_alarms = alerts[alerts.logged_on != "backfill"]
    rev = review.set_index(["unit", "kind", "first_alarm"])
    log = alerts.assign(first_alarm_s=alerts.first_alarm.dt.strftime("%Y-%m-%d"))
    log["review"] = [rev["status"].get((u, k, f), "not reviewed") for u, k, f in zip(log.unit, log.kind, log.first_alarm_s)]
    log["lead"] = [rev["lead_days"].get((u, k, f), np.nan) for u, k, f in zip(log.unit, log.kind, log.first_alarm_s)]
    log["evidence"] = [rev["evidence"].get((u, k, f), "") for u, k, f in zip(log.unit, log.kind, log.first_alarm_s)]
    log["field"] = [f"{prospective.UNIT_NAMES[u]} (logged as {f})" if u in prospective.UNIT_NAMES else f
                    for u, f in zip(log.unit, log.field)]
    reviewed = log[(log.review != "not reviewed") & log.field.isin(prospective.PRIMARY)]

    k1, k2, k3, k4 = st.columns(4)
    for col, v, lab_ in ((k1, len(live_alarms), "live alarms since the rules were frozen"),
                      (k2, len(commits), "rule-v2 alarms committed as hashes"),
                      (k3, len(alerts) - len(live_alarms), "past alarms rebuilt by rule-v1 (2012-2026)"),
                      (k4, f"{int((reviewed.review == 'confirmed').sum())} of {len(reviewed)}",
                       "reviewed past alarms on Dussafu and Ezanga confirmed by the operator")):
        col.markdown(f'<div class="panel"><div class="stat">{v}</div><div class="stat-l">{lab_}</div></div>',
                     unsafe_allow_html=True)
    st.markdown(f"""<div class="panel" style="margin-top:.8rem">
<div style="display:flex;justify-content:space-between;font-size:.9rem;margin-bottom:.4rem">
<span>Pre-registered live test: day <b>{done}</b> of {(END - START).days}</span>
<span class="note">Interim reports 30 Jun 2027 and 31 Jan 2028, verdict by 31 Mar 2029</span></div>
<div class="progress"><span style="width:{done / (END - START).days * 100:.1f}%"></span></div></div>
<div style="height:.6rem"></div>""",
                unsafe_allow_html=True)

    view = log if log_scope != "Live test only" else log[log.logged_on != "backfill"]
    fsel = st.multiselect("Fields", sorted(view.field.dropna().unique()), default=[],
                          placeholder="All fields")
    if fsel:
        view = view[view.field.isin(fsel)]
    table = view.sort_values("first_alarm", ascending=False).assign(
        Logged=lambda d: np.where(d.logged_on == "backfill", "Rebuilt (history)", d.logged_on))[
        ["field", "kind", "first_alarm", "last_alarm", "Logged", "review", "lead", "evidence"]].rename(columns={
            "field": "Field", "kind": "Signal", "first_alarm": "First alarm", "last_alarm": "Last alarm",
            "review": "Review", "lead": "Lead (days)", "evidence": "Evidence"})
    if table.empty:
        st.markdown('<div class="panel note">No alarm since the rules were frozen on 3 and 5 Dec 2026. The daily '
                    'run logs one here as soon as a field stops or restarts sharply.</div>', unsafe_allow_html=True)
    else:
        st.dataframe(
            table.style.map(lambda v: f"color:{REVIEW_TONE.get(v, MIST)};font-weight:600", subset=["Review"])
            .map(lambda v: f"color:{ALARM if v == 'drop' else VERIFIED}", subset=["Signal"]),
            hide_index=True, width="stretch", height=430,
            column_config={"First alarm": st.column_config.DateColumn(format="D MMM YYYY"),
                           "Last alarm": st.column_config.DateColumn(format="D MMM YYYY"),
                           "Lead (days)": st.column_config.NumberColumn(format="%d"),
                           "Evidence": st.column_config.TextColumn(width="large")})
    st.markdown('<div class="note">"Drop": a field\'s flare is seen far less than its own baseline (possible stop). '
                '"Rise": a dark site lights up (possible start-up). Rebuilt alarms are what rule-v1 would have raised '
                'in 2012-2026; only live alarms count in the test. Lead: days between the first alarm and the first '
                'public statement, positive when the satellite was first. rule-v2 alarms stay private until EOG allows '
                'publication: only their hashes are public (data/alerts/rule_v2_commitments.csv).</div>',
                unsafe_allow_html=True)

# ---------------------------------------------------------------- track record
with tab_record:
    st.markdown("#### What the history says")
    st.markdown(f"""<div class="panel note" style="color:{TEXT};font-size:.97rem;line-height:1.55">
<b>Correction, 2 Jan 2027:</b> the four flares shown until now as Etame (Vaalco) are M'Bya (Perenco). Alarms on them were
checked against the wrong company's news, so those hits are withdrawn (docs/CORRECTION_ETAME.md).<br>
On the two fields that can be checked, Dussafu and Ezanga, the alarm caught 2 of 13 known stops and start-ups. One of the
two was found only because the alarm pointed to it; without it, 1 of 12, which <b>luck could explain</b> (p = 0.15).
The live test decides. Best case: Dussafu's maintenance shows as a dark flare in August 2025; BW Energy
disclosed it on 15 October. The maintenance was planned, so the satellite dated it rather than discovered it.
Flare heat does <b>not</b> track production levels: operators change how much gas they flare.</div>""",
                unsafe_allow_html=True)

    def lead_text(d):
        if pd.isna(d):
            return ""
        return f"{d / 7:.0f} weeks ahead" if d >= 7 else "none (operator first or same time)"

    res = (events[events.scored | events.result.eq("Withdrawn")].sort_values("date").assign(lead=lambda d: d.lead_days.map(lead_text))
           .rename(columns={"event": "Event", "satellite": "What the satellite showed", "result": "Result",
                            "lead": "Lead on the announcement"})[["Event", "What the satellite showed", "Result",
                                                                  "Lead on the announcement"]])
    tone = {"Caught": VERIFIED, "Probable": GLOW, "Right direction": "#9AD9C0", "Wrong direction": ALARM,
            "Missed": ALARM, "Seen, no alarm": GLOW, "Withdrawn": SLATE}
    st.markdown(f"#### Scored events: {caught} of {scored} caught")
    st.dataframe(res.style.map(lambda v: f"color:{tone.get(v, '')};font-weight:600", subset=["Result"]),
                 hide_index=True, width="stretch",
                 column_config={"Event": st.column_config.TextColumn(width="large"),
                                "What the satellite showed": st.column_config.TextColumn(width="large"),
                                "Result": st.column_config.TextColumn(width="small")})
    st.markdown("<div class='ctitle'>Gas flared at Gabon's oil sites per year (satellite estimate, billion m3)</div>",
                unsafe_allow_html=True)
    yearly = (monthly[monthly.type == "upstream"].assign(year=lambda d: d.date.dt.year)
              .query("year >= 2013 and year <= 2023").groupby("year").bcm.sum().reset_index())
    st.altair_chart(alt.Chart(yearly).mark_bar(color=FLAME, opacity=.85, cornerRadiusTopLeft=3, cornerRadiusTopRight=3, width={"band": .55}).encode(
        x=alt.X("year:O", title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y("bcm:Q", title="Billion m3"),
        tooltip=["year", alt.Tooltip("bcm:Q", format=".2f")]).properties(
        height=230), width="stretch", theme=None)

# ---------------------------------------------------------------- data and coverage
with tab_data:
    st.markdown("#### Where each view comes from")
    src = pd.DataFrame([
        ["NASA FIRMS, VIIRS night detections", "NASA LANCE", "June 2024 to today, daily", "Field board, night strip, rule-v1", "Public"],
        ["VIIRS Nightfire nightly (v40)", "Earth Observation Group, Colorado School of Mines", "Dec 2025 onwards, downloaded weekly by hand",
         "rule-v2, new sites, Nightfire coverage", "Academic licence, data never published"],
        ["VIIRS Nightfire flare catalog and monthly data", "Earth Observation Group", "2012 to May 2024", "Map, flare heat history", "Public"],
        ["Sentinel-2 and Google imagery, OpenStreetMap", "Copernicus, Google, OSM", "Checked 4-5 Dec 2026 and 1 Jan 2027", "Site identification", "Public"],
        ["Operator reports", "BW Energy, Maurel & Prom, Vaalco", "2014 onwards", "Production, event dates, alarm review", "Public"],
    ], columns=["Source", "Provider", "Period", "Used for", "Access"])
    acc_tone = lambda a: VERIFIED if a == "Public" else GLOW  # noqa: E731
    body = "".join(f"<tr><td><b>{r.Source}</b><div class='note'>{r.Provider}</div></td><td>{r.Period}</td>"
                   f"<td>{r._4}</td><td><span class='badge' style='color:{acc_tone(r.Access)}'>{r.Access}</span></td></tr>"
                   for r in src.itertuples())
    st.markdown(f"<table class='src'><thead><tr><th>Source</th><th>Period</th><th>Used for</th><th>Access</th></tr>"
                f"</thead><tbody>{body}</tbody></table>", unsafe_allow_html=True)

    st.markdown("#### Nightfire collection")
    if coverage is not None and len(coverage):
        cv = coverage.assign(share=coverage.nights / coverage.days_in_month,
                             sat=coverage.satellite.map({"N20": "NOAA-20", "N21": "NOAA-21", "SNPP": "S-NPP"}))
        heat = alt.Chart(cv).mark_rect(cornerRadius=3).encode(
            x=alt.X("month:O", title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y("sat:N", title=None),
            color=alt.Color("share:Q", title="Share of nights", scale=alt.Scale(
                range=["#1E1E1E", EMBER, FLAME, WHITEHOT], domain=[0, 0.2, 0.5, 1], interpolate="rgb")),
            tooltip=["month:O", "sat:N", "nights:Q", "days_in_month:Q"])
        txt = alt.Chart(cv).mark_text(color=TEXT, fontSize=11).encode(x="month:O", y="sat:N", text="nights:Q")
        st.altair_chart((heat + txt).properties(height=120), width="stretch", theme=None)
        st.markdown('<div class="note">Nights downloaded per month and satellite (counts only, no Nightfire content). '
                    'Weekly collection started in late November 2026; earlier months are a one-in-12-nights sample. '
                    'A gap here means rule-v2 could not see an event, never that it invented one.</div>',
                    unsafe_allow_html=True)
    else:
        st.markdown('<div class="note">No Nightfire collection recorded yet.</div>', unsafe_allow_html=True)

    st.markdown("#### Imagery check of every complex")
    ck = checks.assign(nightfire=checks.nightfire_hot_files.astype(str) + " of " + checks.nightfire_files.astype(str))[
        ["complex", "status", "facility", "nightfire", "checked_on", "evidence"]].rename(columns={
            "complex": "Complex", "status": "Status", "facility": "Facility", "nightfire": "Nightfire nights hot",
            "checked_on": "Checked", "evidence": "What was seen"})
    st_tone = {"active": FLAME, "inactive": SLATE, "unclear": GLOW, "exclude": ALARM}
    st.dataframe(ck.style.map(lambda v: f"color:{st_tone.get(v, '')};font-weight:600", subset=["Status"]),
                 hide_index=True, width="stretch", height=360)
    st.markdown('<div class="note">This product was made utilizing VIIRS Nightfire (VNF) nightly data produced by '
                'the Earth Observation Group, Payne Institute for Public Policy, Colorado School of Mines.</div>',
                unsafe_allow_html=True)

# ---------------------------------------------------------------- method
with tab_method:
    st.markdown(f"""<div class="panel about"><div class="who">Arthur Lesbaudy</div>
<div class="what">Business graduate (UTS Sydney, 2026), joining CMA CGM in Abidjan in 2027, then INSEAD's Master in
Management. Flarewatch is an independent project asking one question: can open satellite data show what African oil
fields are doing, early enough to matter to a commodity desk?<br>
<a href="{LINKEDIN}" target="_blank">LinkedIn</a><a href="{GITHUB}" target="_blank">Code on GitHub</a></div></div>""",
                unsafe_allow_html=True)
    m1, m2 = st.columns(2, gap="large")
    m1.markdown("""
#### How a site becomes a field
1. Flare sites from the EOG catalog and from Nightfire are grouped into complexes.
2. Each complex is checked on Sentinel-2 and Google imagery, map labels and operator maps.
3. Facility and attribution confidence are kept separate: a flare can be certain while its field is not.

#### How an alarm is raised
1. A pass counts as clear when enough nearby active flares are seen on it (there is no usable cloud flag).
2. Over 28 days of clear passes, a field seen far less than its 120-day baseline raises a drop; a dark site
   that lights up raises a rise.
3. Alarm days less than a week apart merge into one episode.
""")
    m2.markdown("""
#### How it is kept honest
- **Frozen rules.** rule-v1 (FIRMS, tag `rule-v1`) and rule-v2 (the same rule on Nightfire, tag `rule-v2`) do
  not change during the two-year live test; a test fails if the code drifts.
- **Pre-registered scoring.** What counts as a hit, a miss or a false alarm was written before the first live
  alarm (docs/PREREGISTRATION.md).
- **Append-only logs.** Alarms and reviews are never edited, only added to.
- **Licence.** Nightfire data stay private; rule-v2 alarms are timestamped by salted hashes until EOG allows
  publication.

#### Limits
Faint flares, clouds in September to November, and stops shorter than a week. Few fields publish the
operational news needed to check an alarm.
""")
