"""Sources, licences, downloads and coverage."""

import altair as alt
import pandas as pd
import streamlit as st
import ui

ui.head("Data", "Where everything comes from, what you may reuse, and how complete it is.")
SRC = [
    ("NASA FIRMS, VIIRS night fires", "NASA", "2012 to today, updated daily", "Field board, nightly history, rule-v1", "Open"),
    (
        "VIIRS Nightfire, nightly",
        "Earth Observation Group, Colorado School of Mines",
        "April 2022 to June 2024, February 2025 onwards",
        "rule-v2, rule-v3",
        "Beta, under review with EOG: weekly totals and alarms only, nightly files not shared",
    ),
    ("VIIRS Nightfire flare catalog", "Earth Observation Group", "2012 to 2024", "Flare positions, heat in Gabon", "Non-commercial use with credit; under review with EOG"),
    (
        "Flaring volumes by flare and country",
        "World Bank, Global Flaring and Methane Reduction",
        "2012 to 2025",
        "Map sizes, yearly charts, some names",
        "CC BY 4.0",
    ),
    (
        "Output by oil terminal",
        "Nigerian Upstream Petroleum Regulatory Commission, compiled on GitHub by ProperTofu",
        "2020 to 2026, monthly",
        "Checking alarms in Nigeria",
        "Public figures",
    ),
    ("Field outlines and spill records", "NOSDRA, Nigeria", "As published", "Names in Nigeria", "Public"),
    (
        "Field maps and positions",
        "Offshore magazine, MarineLink, OpenStreetMap (ODbL), Global Energy Monitor (CC BY 4.0), Wikimapia (CC BY-SA)",
        "2004 to 2026",
        "Names",
        "Cited: only distances and links are shown",
    ),
    ("Sentinel-2 images", "Copernicus", "2024 to 2026", "Checking that a facility stands at the flare", "Open"),
    ("Company reports and press", "BW Energy, Maurel & Prom, Vaalco, ANPG and others", "2014 to 2026", "Dates of stops", "Cited"),
]
ui.html(
    "<div class='scroll'><table class='src'><thead><tr><th>Source</th><th>Period</th><th>Used for</th><th>Terms</th></tr></thead><tbody>"
    + "".join(f"<tr><td><b>{a}</b><div class='note'>{b}</div></td><td>{c}</td><td>{d}</td><td>{e}</td></tr>" for a, b, c, d, e in SRC)
    + "</tbody></table></div>"
)

st.markdown("#### Download")
FILES = [
    (ui.REF / "west_africa_flares.csv", "Flares", "Every flare, with its name, evidence and source"),
    (ui.REF / "field_stops.csv", "Past stops", "Dated stops with causes and sources"),
    (ui.REF / "west_africa_volumes.csv", "Volumes", "Gas flared per flare and year"),
    (ui.TRUTH / "nigeria_output.csv", "Nigerian output", "Monthly output of eight fields"),
    (ui.VNF / "weekly.csv", "Nightfire, weekly", "Clear passes and sightings per field"),
]
have = [f for f in FILES if f[0].exists()]
for col, (path, name, text) in zip(st.columns(len(have)), have):
    col.download_button(name, path.read_bytes(), path.name, "text/csv", icon=":material/download:", width="stretch")
    col.caption(text)

st.markdown("#### Nightfire nights held")
cov = ui.read(ui.ALERTS / "rule_v2_coverage.csv")
cov = cov[cov.satellite == "N20"].assign(year=lambda d: d.month.str[:4], m=lambda d: d.month.str[5:].astype(int), share=lambda d: d.nights / d.days_in_month)
cov["name"] = pd.to_datetime(cov.month).dt.strftime("%b")
months = [pd.Timestamp(2000, i, 1).strftime("%b") for i in range(1, 13)]
base = alt.Chart(cov).encode(x=alt.X("name:O", sort=months, title=None, scale=alt.Scale(domain=months), axis=alt.Axis(labelAngle=0)), y=alt.Y("year:O", title=None))
st.altair_chart(
    (
        base.mark_rect(cornerRadius=3, stroke=ui.NIGHT, strokeWidth=2).encode(
            color=alt.Color("share:Q", legend=None, scale=alt.Scale(domain=[0, 1], range=["#1C130D", "#A34814"])),
            tooltip=["month:N", "nights:Q", alt.Tooltip("days_in_month:Q", title="nights in the month")],
        )
        + base.mark_text(color=ui.TEXT, fontSize=12).encode(text="nights:Q")
    ).properties(height=40 * cov.year.nunique() + 30),
    width="stretch",
    theme=None,
)
ui.html('<div class="note">NOAA-20 nights per month. A missing night can hide a stop, never invent one.</div>')

with st.expander("Image check of each Gabon complex"):
    ck = ui.read(ui.REF / "site_checks.csv")
    st.dataframe(
        ck[["complex", "status", "facility", "checked_on", "evidence"]],
        hide_index=True,
        width="stretch",
        column_config={
            "complex": "Complex",
            "status": "Status",
            "facility": "Facility",
            "checked_on": "Checked",
            "evidence": st.column_config.TextColumn("What was seen", width="large"),
        },
    )
ui.html(f"<div class='note'>{ui.link(ui.DOCS + 'DATA_SOURCES.md', 'File-by-file provenance and known limits')}</div>")
