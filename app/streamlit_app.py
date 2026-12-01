"""Flarewatch Gabon dashboard: `streamlit run app/streamlit_app.py` from the repo root.

Reads data/reference (EOG 2012-2024 sites and monthly data, field matches), data/truth
(reported production) and, if present, the FIRMS CSVs in data/raw/firms (June 2024 onwards).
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

# Known events per field, used as markers on the charts
EVENTS = {
    "Dussafu": [("2018-09-01", "Tortue first oil"), ("2024-01-01", "MaBoMo on stream (2024)")],
    "Etame": [("2022-09-01", "Shut-in, switch to new FSO")],
    "Ezanga": [("2020-04-01", "Output cap (OPEC+ period)"), ("2025-11-01", "Export pipeline problems")],
}

st.set_page_config(page_title="Flarewatch Gabon", layout="wide")


@st.cache_data
def load():
    sites = pd.read_csv(REF / "gabon_sites.csv")
    monthly = pd.read_csv(REF / "gabon_monthly_2012_2024.csv")
    monthly["date"] = pd.to_datetime(monthly["month"])
    matches = pd.read_csv(REF / "field_matches.csv", dtype=str)
    truth = pd.read_csv(TRUTH / "production_quarterly.csv", parse_dates=["period_start", "period_end"])
    return sites, monthly, matches, truth


@st.cache_data(show_spinner="Reading FIRMS detections...")
def firms_monthly(site_ids: tuple[int, ...]):
    try:
        from flarewatch import firms
        d = firms.match_sites(firms.load_night())
    except FileNotFoundError:
        return None
    c = firms.clear_pass_signal(d, list(site_ids))
    m = c.assign(date=c.date.dt.to_period("M").dt.to_timestamp()).groupby("date").agg(
        heat=("frp", "mean"), passes=("frp", "size"))
    return m[m.passes >= 3].reset_index()


sites, monthly, matches, truth = load()

field_sites = {}
for _, r in matches.iterrows():
    ids = [int(x) for x in str(r["site_id"]).split(",") if x.strip().isdigit()]
    if ids:
        field_sites[r["field"]] = ids
site_field = {sid: f for f, ids in field_sites.items() for sid in ids}

oil = sites[sites.type == "upstream"].copy()
oil["field"] = oil.site_id.map(site_field).fillna("Not identified yet")
oil["identified"] = oil.field != "Not identified yet"
oil["bcm"] = oil.bcm_total.round(3)

# ---------------------------------------------------------------- header
st.title("Flarewatch Gabon")
st.markdown(
    "#### Gas flares seen from space catch **start-ups, shutdowns and equipment changes** on Gabon's oil fields. "
    "They do **not** measure production levels or moderate disruptions."
)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Oil flare sites tracked", len(oil))
c2.metric("Matched to a field by OSINT", int(oil.identified.sum()))
c3.metric("Gas flared, 2012 to May 2024", f"{oil.bcm_total.sum():.1f} bcm")
c4.metric("Events caught", "3 of 6")

tab_map, tab_field, tab_find, tab_method = st.tabs(["Map", "Field explorer", "Findings", "Method and sources"])

# ---------------------------------------------------------------- map
with tab_map:
    oil["radius"] = np.sqrt(oil.bcm_total.clip(lower=0)) * 9000 + 900
    oil["color"] = oil.identified.map({True: [240, 112, 42, 230], False: [138, 143, 152, 150]})
    labels = (oil[oil.identified].groupby("field").agg(lat=("lat", "mean"), lon=("lon", "mean")).reset_index())
    short = {"Etame Marin platforms": "Etame", "Etame former FPSO": "", "Dussafu FPSO BW Adolo": "Dussafu",
             "Ezanga central production facility (Onal area)": "Ezanga (M&P)", "PG2 (Port-Gentil peninsula)": "PG2 (Total)"}
    labels["name"] = labels.field.map(short).fillna(labels.field.str.split(" ").str[0])
    labels = labels[(labels.name != "") & ~labels.field.str.contains("former|hot spot", case=False)]
    st.pydeck_chart(pdk.Deck(
        map_style=pdk.map_styles.CARTO_DARK,
        initial_view_state=pdk.ViewState(latitude=-2.1, longitude=10.0, zoom=6.3),
        layers=[
            pdk.Layer("ScatterplotLayer", oil, get_position="[lon, lat]", get_radius="radius",
                      get_fill_color="color", pickable=True, stroked=True,
                      get_line_color=[255, 255, 255, 80], line_width_min_pixels=1),
            pdk.Layer("TextLayer", labels, get_position="[lon, lat]", get_text="name", get_size=15, get_text_anchor="'start'", get_alignment_baseline="'center'",
                      get_color=[255, 255, 255, 230], get_pixel_offset=[14, 0]),
        ],
        tooltip={"text": "Site {site_id} ({complex})\n{field}\nFlared 2012-2024: {bcm} bcm"},
    ), height=620)
    st.caption("Orange: flare sites matched to a field on satellite imagery or maps. Grey: not identified yet. "
               "Circle size: gas flared 2012-2024. Hover a circle for details.")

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
    fr = firms_monthly(tuple(ids))
    t = truth[truth.field.str.startswith(key)].copy()
    t["bopd"] = t.gross_bopd.fillna(t.value)

    x_dom = [pd.Timestamp("2012-01-01"), pd.Timestamp("2027-01-01")]
    x = alt.X("date:T", scale=alt.Scale(domain=x_dom), axis=alt.Axis(format="%Y", tickCount="year", title=None))
    ev = pd.DataFrame(EVENTS.get(key, []), columns=["date", "event"])
    ev["date"] = pd.to_datetime(ev["date"]) if len(ev) else ev["date"]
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
    res = pd.DataFrame({
        "Event": ["Dussafu first oil, Sept 2018", "Etame production ship removed, 2022",
                  "Etame shut-in for new storage vessel, late 2022", "Dussafu output +20%, 2025",
                  "Etame output -9%, 2025", "Ezanga pipeline problems, Nov-Dec 2025"],
        "Satellite": ["New flare appears that month", "Flare goes dark for good", "All 4 platform flares go quiet",
                      "Flare heat +80%", "Flare heat +24%", "No change vs the year before"],
        "Result": ["Caught", "Caught", "Caught", "Right direction", "Wrong direction", "Missed"],
    })
    colors = {"Caught": "#3BB273", "Right direction": "#8FCB9B", "Wrong direction": "#E07A5F", "Missed": "#E07A5F"}
    st.dataframe(res.style.map(lambda v: f"color: {colors.get(v, '')}; font-weight: 600", subset=["Result"]),
                 hide_index=True, width="stretch")
    st.markdown(
        "- **Levels fail:** estimating barrels from flare heat did worse than a naive average (32-43% error vs 16-23%).\n"
        "- **Why:** operators keep changing how much gas they flare rather than reuse. Maurel & Prom cut flaring 47% "
        "from 2020 to 2022 while output fell 13%, then raised it 24% in 2025 while output fell 6%.\n"
        "- **What works:** big binary changes (start-ups, shutdowns, facility swaps) stand out clearly.")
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
