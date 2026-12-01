"""Flarewatch Gabon dashboard: `streamlit run app/streamlit_app.py` from the repo root.

Reads data/reference (EOG 2012-2024 sites and monthly data, field matches), data/truth
(reported production) and, if present, the FIRMS CSVs in data/raw/firms (2024 onwards).
"""
import sys
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
REF, TRUTH = ROOT / "data" / "reference", ROOT / "data" / "truth"

st.set_page_config(page_title="Flarewatch Gabon", layout="wide")
st.title("Flarewatch Gabon")
st.caption("Do gas flares seen from space reveal what happens on Gabon's oil fields? "
           "Satellite data: VIIRS Nightfire (Earth Observation Group, Colorado School of Mines) 2012-2024, "
           "NASA FIRMS 2024 onwards. Production: operators' annual reports.")


@st.cache_data
def load():
    sites = pd.read_csv(REF / "gabon_sites.csv")
    monthly = pd.read_csv(REF / "gabon_monthly_2012_2024.csv")
    monthly["date"] = pd.to_datetime(monthly["month"])
    matches = pd.read_csv(REF / "field_matches.csv", dtype=str)
    truth = pd.read_csv(TRUTH / "production_quarterly.csv", parse_dates=["period_start", "period_end"])
    return sites, monthly, matches, truth


@st.cache_data
def load_firms(site_ids: tuple[int, ...]):
    try:
        from flarewatch import firms
        d = firms.match_sites(firms.load_night())
    except FileNotFoundError:
        return None
    c = firms.clear_pass_signal(d, list(site_ids))
    return c.assign(month=c.date.dt.to_period("M").dt.to_timestamp()).groupby("month").frp.mean()


sites, monthly, matches, truth = load()

# Which catalog sites belong to which identified field
field_sites = {}
for _, r in matches.iterrows():
    ids = [int(x) for x in str(r["site_id"]).split(",") if x.strip().isdigit()]
    if ids:
        field_sites[r["field"]] = ids
site_field = {sid: f for f, ids in field_sites.items() for sid in ids}

oil = sites[sites.type == "upstream"].copy()
oil["field"] = oil.site_id.map(site_field).fillna("not identified")
oil["identified"] = oil.field != "not identified"
oil["color"] = oil.identified.map({True: [230, 90, 30, 220], False: [120, 120, 120, 160]})
oil["bcm"] = oil.bcm_total.round(3)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Oil flare sites (2012-2021 catalog)", len(oil))
c2.metric("Identified by OSINT", int(oil.identified.sum()))
c3.metric("Gas flared 2012-May 2024", f"{oil.bcm_total.sum():.1f} bcm")
c4.metric("Fields with reported production", truth.field.nunique())

st.subheader("Map")
st.pydeck_chart(pdk.Deck(
    initial_view_state=pdk.ViewState(latitude=-1.9, longitude=9.9, zoom=6.2),
    layers=[pdk.Layer("ScatterplotLayer", oil, get_position="[lon, lat]",
                      get_radius="bcm * 40000 + 1500", get_fill_color="color", pickable=True)],
    tooltip={"text": "Site {site_id} ({complex})\n{field}\nFlared 2012-24: {bcm} bcm"},
))
st.caption("Orange: sites matched to a field. Grey: not yet identified. Size: gas flared 2012-2024.")

st.subheader("Field view")
field = st.selectbox("Field", list(field_sites))
ids = field_sites[field]
row = matches[matches.field == field].iloc[0]
st.markdown(f"**Operator:** {row['operator']}  \n**Confidence:** {row['confidence']}  \n**Evidence:** {row['evidence']}")

eog = (monthly[monthly.site_id.isin(ids)].groupby("date").mean_rh_mw.sum()
       .rename("Flare heat, EOG (MW)"))
series = [eog]
fr = load_firms(tuple(ids))
if fr is not None:
    series.append(fr.rename("Flare heat per clear pass, FIRMS (MW)"))
st.line_chart(pd.concat(series, axis=1))
if fr is None:
    st.info("FIRMS data not found: put the FIRMS CSVs in data/raw/firms to extend the chart past May 2024.")

key = field.split(" (")[0].split(" ")[0]
t = truth[truth.field.str.startswith(key)]
if len(t):
    v = t.gross_bopd.fillna(t.value)
    st.bar_chart(pd.Series(v.values, index=t.period_start.dt.strftime("%Y-%m"), name="Reported production (b/d)"))
    st.caption(f"Basis: {', '.join(t.basis.unique())}. Source: operators' annual reports.")
else:
    st.caption("No public field-level production for this site.")

st.subheader("What the satellite catches")
st.table(pd.DataFrame({
    "Event": ["Dussafu first oil (Sept 2018)", "Etame production ship removed (2022)",
              "Etame shut-in for new storage vessel (late 2022)", "Dussafu output +20% (2025)",
              "Etame output -9% (2025)", "Ezanga pipeline problems (Nov-Dec 2025)"],
    "Result": ["Caught", "Caught", "Caught", "Right direction", "Wrong direction", "Missed"],
}))
st.caption("Flares reveal start-ups, shutdowns and facility changes, not production levels or moderate disruptions. "
           "See docs/RESULTS_v1.md and docs/RESULTS_v2.md.")
