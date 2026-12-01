"""Minimal dashboard: run `streamlit run app/streamlit_app.py` after the pipeline."""
from pathlib import Path
import pandas as pd
import pydeck as pdk
import streamlit as st

P = Path(__file__).resolve().parents[1] / "data" / "processed"
st.set_page_config(page_title="Flarewatch Gabon", layout="wide")
st.title("Flarewatch Gabon")

if not (P / "sites.csv").exists():
    st.warning("No processed data yet. Download VNF files into data/raw and run the pipeline.")
    st.stop()

sites = pd.read_csv(P / "sites.csv")
monthly = pd.read_csv(P / "monthly.csv")
dark = pd.read_csv(P / "dark_sites.csv")
night = pd.read_parquet(P / "nightly.parquet")
st.caption(f"Data as of {pd.to_datetime(night['date']).max():%d %b %Y}")

c1, c2, c3 = st.columns(3)
c1.metric("Flare sites", len(sites))
c2.metric("Flagged dark (check clouds)", len(dark))
c3.metric("Nights covered", night["date"].nunique())

st.pydeck_chart(pdk.Deck(
    initial_view_state=pdk.ViewState(latitude=-1.0, longitude=10.0, zoom=5.5),
    layers=[pdk.Layer("ScatterplotLayer", sites, get_position="[lon, lat]",
                      get_radius="mean_rh_mw * 400 + 1500", get_fill_color=[230, 90, 30, 170], pickable=True)],
    tooltip={"text": "Site {site_id}\nNights seen: {nights}\nMean heat: {mean_rh_mw} MW"},
))

site = st.selectbox("Site", sites.site_id)
st.line_chart(monthly[monthly.site_id == site].set_index("month")["mean_rh_mw"])
st.subheader("Dark sites")
st.dataframe(dark)
