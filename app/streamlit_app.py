"""Flarewatch Gabon dashboard: `streamlit run app/streamlit_app.py` from the repo root.

Reads data/reference (EOG 2012-2024 sites and monthly data, field matches, events), data/truth
(reported production) and FIRMS (June 2024 onwards): the raw CSVs in data/raw/firms if present,
otherwise the committed summary data/reference/firms_monthly_fields.csv (used online).
"""
import sys
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
REF, TRUTH = ROOT / "data" / "reference", ROOT / "data" / "truth"
ORANGE, GREY, BLUE = "#F0702A", "#8A8F98", "#4C9BE8"

import importlib  # noqa: E402

from flarewatch import eog_monthly, fields, firms  # noqa: E402  (needs the sys.path line above)

# Streamlit reruns only this file on a code change; modules under src/ stay cached in memory,
# so a push that changes both would mix new app code with old package code. Reload them each run.
for _m in (eog_monthly, fields, firms):
    importlib.reload(_m)

st.set_page_config(page_title="Flarewatch Gabon", layout="wide")


def _stamp() -> tuple:
    """Modification times of the reference files: part of the cache key, so a push of new data is never
    hidden by tables cached in memory from the previous version (Streamlit only watches the code)."""
    return tuple(p.stat().st_mtime for p in sorted(REF.glob("*.csv")) + sorted(TRUTH.glob("*.csv")))


@st.cache_data
def load(stamp: tuple):
    sites = pd.read_csv(REF / "gabon_sites.csv")
    monthly = pd.read_csv(REF / "gabon_monthly_2012_2024.csv")
    monthly["date"] = pd.to_datetime(monthly["month"])
    matches = pd.read_csv(REF / "field_matches.csv", dtype=str)
    truth = pd.read_csv(TRUTH / "production_quarterly.csv", parse_dates=["period_start", "period_end"])
    return sites, monthly, matches, truth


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


sites, monthly, matches, truth = load(_stamp())
events = fields.events()
caught, scored = fields.score_summary()

field_sites = fields.field_sites()
site_field = {sid: f for f, ids in field_sites.items() for sid in ids}
conf = matches.set_index("field").to_dict("index")  # field -> {column: value}

oil = sites[sites.type == "upstream"].copy()
oil["field"] = oil.site_id.map(site_field).fillna("Not identified yet")
oil["identified"] = oil.field != "Not identified yet"
oil["bcm"] = oil.bcm_total.round(3)

# Sites missing from the EOG 2012-24 catalog (Nightfire or Sentinel-2, checked on imagery): display only,
# the frozen alarm uses the EOG catalog alone.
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


# ---------------------------------------------------------------- header
st.title("Flarewatch Gabon")
st.markdown(
    "#### Gas flares seen from space catch **start-ups, shutdowns and equipment changes** on Gabon's oil fields. "
    "They do **not** measure production levels or moderate disruptions."
)
c1, c2, c3, c4 = st.columns(4)
_flaring_extra = extra[extra.flare_seen == "yes"]
_status_all = pd.concat([oil.field, _flaring_extra.field]).map(site_status)
c1.metric("Oil flare sites tracked", len(oil) + len(_flaring_extra),
          help=f"{len(oil)} in the EOG 2012-24 catalog, {len(_flaring_extra)} found since with Nightfire or Sentinel-2")
c2.metric("Field named (OSINT)", int((_status_all == "named").sum()),
          help=f"Plus {int((_status_all == 'facility').sum())} confirmed oil facilities whose field is not named yet")
c3.metric("Gas flared, 2012 to May 2024", f"{oil.bcm_total.sum():.1f} bcm")
c4.metric("Events caught", f"{caught} of {scored}")

# Live status from the daily run of the frozen alarm (data/alerts, written by flarewatch.live)
_status = ROOT / "data" / "alerts" / "status.json"
if _status.exists():
    import json as _json
    stt = _json.loads(_status.read_text())
    icon = {"normal": "🟢", "cloudy": "⚪", "too faint": "⚪"}
    st.markdown(f"**Today ({stt['rule']}, satellite data to {stt['data_until']})**  " + "  ·  ".join(
        f"{icon.get(f['state'], '🔴')} {f['field']} {f['state']}" for f in stt["fields"]))
    _log = pd.read_csv(ROOT / "data" / "alerts" / "alerts.csv")
    live_calls = _log[_log.logged_on != "backfill"]
    st.caption(f"Live alarm log: {len(live_calls)} real-time alarms since the rule was frozen "
               "(data/alerts/alerts.csv, append-only). Grey = too few clear nights in the last 28 days, or a flare too faint for FIRMS to judge.")

tab_map, tab_field, tab_find, tab_method = st.tabs(["Map", "Field explorer", "Findings", "Method and sources"])

# ---------------------------------------------------------------- map
with tab_map:
    COLORS = {"named": [240, 112, 42, 230], "facility": [76, 155, 232, 210], "unchecked": [138, 143, 152, 150],
              "platform": [200, 205, 215, 140]}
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
    pts["color"] = pts.status.map(COLORS)
    pts["state"] = pts.status.map({"named": "Field named", "facility": "Oil facility confirmed, field not named yet",
                                   "unchecked": "Not checked yet", "platform": "Offshore platform"})

    lab = matches[matches.get("label", pd.Series("", index=matches.index)).fillna("") != ""].copy()
    lab["lat"] = pd.to_numeric(lab.lat, errors="coerce")
    lab["lon"] = pd.to_numeric(lab.lon, errors="coerce")
    labels = lab.dropna(subset=["lat", "lon"])[["label", "lat", "lon"]]
    st.pydeck_chart(pdk.Deck(
        map_style=pdk.map_styles.CARTO_DARK,
        initial_view_state=pdk.ViewState(latitude=-2.1, longitude=10.0, zoom=6.3),
        layers=[
            pdk.Layer("ScatterplotLayer", pts, get_position="[lon, lat]", get_radius="radius",
                      get_fill_color="color", pickable=True, stroked=True,
                      get_line_color=[255, 255, 255, 80], line_width_min_pixels=1),
            pdk.Layer("TextLayer", labels, get_position="[lon, lat]", get_text="label", get_size=14,
                      get_text_anchor="'start'", get_alignment_baseline="'center'",
                      get_color=[255, 255, 255, 230], get_pixel_offset=[14, 0]),
        ],
        tooltip={"text": "{name}\n{field}\n{state}\n{history}"},
    ), height=620)
    st.caption(
        "Orange: field named (map labels, operator maps, timing). Blue: oil facility confirmed on imagery, field not "
        "named yet. Grey: not checked yet. Small pale dots: offshore platforms with no flare seen (usually wellhead "
        "platforms feeding a central one). Circle size: gas flared 2012-2024 (fixed size for sites found since). "
        "Hover a circle for details. Sites found since 2024 were located with VIIRS Nightfire (VNF) nightly data "
        "produced by the Earth Observation Group, Payne Institute for Public Policy, Colorado School of Mines, "
        "and checked on Sentinel-2 or Google imagery.")

# ---------------------------------------------------------------- field explorer
with tab_field:
    field = st.selectbox("Field", list(field_sites))
    ids = field_sites[field]
    row = matches[matches.field == field].iloc[0]
    key = field.split(" ")[0]

    i1, i2 = st.columns([1, 3])
    i1.markdown(f"**Operator**  \n{row['operator']}  \n\n**Confidence**  \n{row['confidence']}")
    i2.markdown(f"**Evidence**  \n{row['evidence']}")

    eog = (monthly[monthly.site_id.isin(ids) & (monthly.clear_obs >= 2)]
           .groupby("date").mean_rh_mw.sum().reset_index(name="heat"))
    fr = firms_monthly(field, tuple(ids))
    t = truth[truth.field.str.startswith(key)].copy()
    t["bopd"] = t.gross_bopd.fillna(t.value)

    x_dom = [pd.Timestamp("2012-01-01"), pd.Timestamp("2027-01-01")]
    x = alt.X("date:T", scale=alt.Scale(domain=x_dom), axis=alt.Axis(format="%Y", tickCount="year", title=None))
    ev = events.loc[(events.field == key) & events.label.notna(), ["date", "label"]].rename(columns={"label": "event"})
    rules = alt.Chart(ev).mark_rule(color="#FFD166", strokeDash=[4, 3]).encode(x=x, tooltip=["event"])
    rule_text = alt.Chart(ev).mark_text(color="#FFD166", align="left", dx=4, dy=-4, fontSize=11, baseline="top").encode(
        x=x, y=alt.value(4), text="event")

    eog_chart = alt.Chart(eog).mark_line(color=ORANGE, strokeWidth=1.6).encode(
        x=x, y=alt.Y("heat:Q", title="Flare heat (MW)"), tooltip=[alt.Tooltip("date:T", format="%b %Y"), "heat:Q"])
    top = alt.layer(eog_chart, rules, rule_text).properties(
        height=230, width=1080, title="Flare heat, Earth Observation Group monthly data (2012 to May 2024)")

    panels = [top]
    if fr is not None and len(fr):
        fr_chart = alt.Chart(fr).mark_line(color=BLUE, strokeWidth=1.6, point=alt.OverlayMarkDef(size=12)).encode(
            x=x, y=alt.Y("heat:Q", title="Heat per clear pass (MW)"),
            tooltip=[alt.Tooltip("date:T", format="%b %Y"), alt.Tooltip("heat:Q", format=".2f"), "passes:Q"])
        panels.append(alt.layer(fr_chart, rules).properties(
            height=150, width=1080, title="Flare heat, NASA FIRMS (June 2024 onwards): different sensor product, not on the same scale"))
    if len(t):
        prod = alt.Chart(t).mark_rule(color="#E6E6E6", strokeWidth=4).encode(
            x=alt.X("period_start:T", scale=alt.Scale(domain=x_dom), axis=alt.Axis(format="%Y", title=None)),
            x2="period_end:T", y=alt.Y("bopd:Q", title="Barrels per day", scale=alt.Scale(zero=False)),
            tooltip=[alt.Tooltip("period_start:T", format="%b %Y"), alt.Tooltip("bopd:Q", format=",.0f"), "basis:N"])
        panels.append(alt.layer(prod, rules).properties(
            height=170, width=1080, title="Reported production (barrels per day, operator reports)"))
    st.altair_chart(alt.vconcat(*panels).resolve_scale(x="shared").configure_view(stroke=None)
                    .configure_axis(gridColor="#2A2F3A", labelColor="#B0B4BC", titleColor="#B0B4BC")
                    .configure_title(color="#E6E6E6", fontSize=13, anchor="start"),
                    width="content")
    if not len(t):
        st.caption("No public field-level production for this site: tracked by flare activity only.")
    if fr is None:
        st.info("Add the FIRMS CSVs to data/raw/firms to extend the record past May 2024.")

# ---------------------------------------------------------------- findings
with tab_find:
    st.markdown("### What the satellite catches")
    def lead_text(d):
        if pd.isna(d):
            return ""
        return f"{d / 7:.0f} weeks ahead" if d >= 7 else "none (operator first or same time)"

    res = (events.query("scored").sort_values("date").assign(lead=lambda d: d.lead_days.map(lead_text))
           .rename(columns={"event": "Event", "satellite": "Satellite", "result": "Result", "lead": "Lead vs announcement"})
           [["Event", "Satellite", "Result", "Lead vs announcement"]])
    colors = {"Caught": "#3BB273", "Probable": "#C9B458", "Right direction": "#8FCB9B", "Wrong direction": "#E07A5F",
              "Missed": "#E07A5F", "Seen, no alarm": "#C9B458"}
    st.dataframe(res.style.map(lambda v: f"color: {colors.get(v, '')}; font-weight: 600", subset=["Result"]),
                 hide_index=True, width="stretch")
    st.markdown(
        "- **Levels fail:** estimating barrels from flare heat did worse than a naive average (32-43% error vs 16-23%).\n"
        "- **Why:** operators keep changing how much gas they flare rather than reuse. Maurel & Prom cut flaring 47% "
        "from 2020 to 2022 while output fell 13%, then raised it 24% in 2025 while output fell 6%.\n"
        "- **What works:** big binary changes (start-ups, shutdowns, facility swaps) stand out clearly.\n"
        "- **Lead time:** Dussafu's 2025 maintenance shows as a dark flare in August; BW Energy disclosed it on "
        "15 October, about 6 weeks after the August data closed. In 2026 the operator spoke the same month.")
    yearly = (monthly[monthly.type == "upstream"].assign(year=lambda d: d.date.dt.year)
              .query("year >= 2013 and year <= 2023").groupby("year").bcm.sum().reset_index())
    st.altair_chart(alt.Chart(yearly).mark_bar(color=ORANGE).encode(
        x=alt.X("year:O", title=None), y=alt.Y("bcm:Q", title="Billion m3 flared"),
        tooltip=["year", alt.Tooltip("bcm:Q", format=".2f")]).properties(
        height=260, title="Gas flared at Gabon's oil sites per year (satellite estimate)"), width="stretch")

# ---------------------------------------------------------------- method
with tab_method:
    st.markdown("""
**Question.** Can a commodity desk use free satellite data to see what is happening on West African oil fields?

**Data**
- VIIRS Nightfire multiyear flare catalog and monthly site data, 2012 to May 2024 (Earth Observation Group, Colorado School of Mines).
- NASA FIRMS VIIRS night detections from three satellites, June 2024 onwards, matched to catalog sites within 1 km.
- Copernicus Sentinel-2 imagery and OpenStreetMap labels to identify sites.
- Production and flaring from BW Energy, Maurel & Prom and Vaalco Energy annual reports.

**Method**
1. Group flare sites into complexes and rank them by gas flared.
2. Identify sites on imagery, map labels and timing (a flare appearing the month a field starts up).
3. Compare flare heat with reported production: fit on early years, test on later ones.
4. For FIRMS, which has no cloud flag, a pass counts as clear if a nearby reference flare was seen.

**Limits.** Three scored fields, a few years each; operators report on different bases; cloud cover handled by proxy.

Code and data: see the repository README.
""")
