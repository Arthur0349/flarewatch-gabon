"""Home: every flare of the seven countries, what it is called and how sure the name is."""

import altair as alt
import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st
import ui

flares, vol, countries, live_fields, _, _ = ui.tables()
year = int(vol.year.max())
burning = flares[flares.level != "platform"]
VIEWS = {
    "All countries": (0.0, 9.5, 4.6),
    "Nigeria": (4.9, 6.4, 6.6),
    "Gabon": (-2.1, 9.7, 6.5),
    "Angola": (-7.0, 12.2, 6.3),
    "Congo": (-4.7, 11.8, 7.5),
    "Cameroon": (4.0, 9.3, 6.9),
    "Equatorial Guinea": (3.0, 8.9, 6.9),
    "DR Congo": (-5.9, 12.3, 9.0),
}

ui.html(f"""<div class="hero"><div><h1>Flarewatch West Africa</h1>
<div class="sub">Oil fields burn off gas, and satellites see the flames every night. This project names {len(burning)} flares in seven countries and
tests whether a flare going dark reveals that a field has stopped. It does not measure how much oil is produced.</div></div></div>""")

c1, c2 = st.columns([8, 4], gap="large")
country = c1.pills("Country", list(VIEWS), default="All countries") or "All countries"
here = flares if country == "All countries" else flares[flares.country == country]
fire = here[here.level != "platform"]
options = fire[fire.name != ""].sort_values(["name", "country"])
label = {r.flare_id: f"{r.name} ({r.country}, flare {r.flare_id})" for r in options.itertuples(index=False)}
asked = st.query_params.get("flare", "")
if asked.isdigit() and int(asked) in label and "flare_pick" not in st.session_state:
    st.session_state.flare_pick = int(asked)
if st.session_state.get("flare_pick") not in label:
    st.session_state.flare_pick = None
pick = c2.selectbox("Find a flare by name", list(label), format_func=label.get, index=None, key="flare_pick", placeholder="Type a field, for example Dalia")

tot = countries[(countries.year == year) & (countries.country.isin(here.country.unique()))]
ui.cards(
    [
        (len(fire), "flares on the map"),
        (f"{(fire.level == 'confirmed').mean():.0%}", "with a confirmed name"),
        (f"{tot.flared_bcm.sum():.1f} bcm", f"gas flared in {year}"),
        (int(live_fields.country.isin(here.country).sum()), "fields in the 2027 live test"),
    ]
)

# ---------------------------------------------------------------- map
last = vol[vol.year == year].set_index("flare_id").bcm
pts = here.assign(bcm=here.flare_id.map(last))
rgb = {k: [int(v[1][i : i + 2], 16) for i in (1, 3, 5)] + [215 if k in ("confirmed", "probable") else 170] for k, v in ui.LEVELS.items()}
pts["color"] = pts.level.map(rgb)
pts["radius"] = np.sqrt(pts.bcm.fillna(0).clip(lower=0)) * 30000 + 700
pts["title"] = np.where(pts.name != "", pts.name, np.where(pts.level == "platform", "Platform without a flare", "Unnamed flare"))
pts["line1"] = pts.country + np.where(pts.operator != "", ", " + pts.operator, "")
pts["line2"] = pts.level.map({k: v[0] for k, v in ui.LEVELS.items()})
pts["line3"] = [f"{b * 1000:.0f} million m3 flared in {year}" if pd.notna(b) else "" for b in pts.bcm]
trial = pts[pts.flare_id.isin(live_fields.flare_id)]
trial = trial.assign(tag=trial.flare_id.map(live_fields.set_index("flare_id").field))
keep = ["flare_id", "lon", "lat", "color", "radius", "title", "line1", "line2", "line3"]
layers = [
    pdk.Layer(
        "ScatterplotLayer",
        pts.sort_values("radius", ascending=False)[keep],
        id="flares",
        get_position="[lon, lat]",
        get_radius="radius",
        radius_min_pixels=3,
        radius_max_pixels=34,
        get_fill_color="color",
        pickable=True,
        auto_highlight=True,
        stroked=True,
        get_line_color=[0, 0, 0, 200],
        line_width_min_pixels=1,
    ),
    pdk.Layer(
        "TextLayer",
        trial[["lon", "lat", "tag"]],
        get_position="[lon, lat]",
        get_text="tag",
        get_size=13,
        get_text_anchor=pdk.types.String("start"),
        get_alignment_baseline=pdk.types.String("center"),
        get_color=[242, 242, 242, 235],
        get_pixel_offset=[12, 0],
        font_family=pdk.types.String("Arial"),
        size_units=pdk.types.String("pixels"),
    ),
]
lat, lon, zoom = VIEWS[country]
if pick:
    p = pts[pts.flare_id == pick]
    lat, lon, zoom = float(p.lat.iloc[0]), float(p.lon.iloc[0]), 9.5
    layers.append(
        pdk.Layer(
            "ScatterplotLayer",
            p[["lon", "lat"]],
            get_position="[lon, lat]",
            get_radius=10,
            radius_min_pixels=20,
            filled=False,
            stroked=True,
            get_line_color=[255, 197, 107, 255],
            line_width_min_pixels=2,
        )
    )
event = st.pydeck_chart(
    pdk.Deck(
        map_style=pdk.map_styles.CARTO_DARK,
        layers=layers,
        initial_view_state=pdk.ViewState(latitude=lat, longitude=lon, zoom=zoom),
        tooltip={"text": "{title}\n{line1}\n{line2}\n{line3}"},
    ),
    height=600,
    on_select="rerun",
    selection_mode="single-object",
    key=f"map_{country}_{pick}",
)
ui.html(
    '<div class="legend">'
    + "".join(f'<span title="{t}"><i style="background:{c}"></i>{n}</span>' for k, (n, c, t) in ui.LEVELS.items() if k in ("confirmed", "probable"))
    + f'<span><i style="background:{ui.SLATE}"></i>Name doubtful or missing</span><span><i style="background:#D2D2D2"></i>Platform without a flare</span>'
    + f"<span>Circle size: gas flared in {year}. Labels: fields in the live test. Click a circle for its evidence.</span></div>"
)

# ---------------------------------------------------------------- one flare
clicked = (event.selection.objects.get("flares") or [None])[0] if event and event.selection else None
chosen = int(clicked["flare_id"]) if clicked else pick
if chosen:
    r = flares[flares.flare_id == chosen].iloc[0]
    name, tone, why = ui.LEVELS[r.level]
    a, b = st.columns([6, 6], gap="large")
    with a:
        ui.html(f"""<div class="panel"><h4>{r["name"] or "Unnamed site"}</h4><div class="kv">
<div>Country</div><div>{r.country}{", " + r.setting if r.setting else ""}</div><div>Operator</div><div>{r.operator or "To check"}</div>
<div>Name</div><div>{ui.badge(name, tone)} <span class="note">{why}.</span></div>
<div>Evidence</div><div>{r.evidence} {ui.link(r.source)}</div>
<div>Position</div><div>{r.lat:.4f}, {r.lon:.4f} (flare {r.flare_id})</div></div></div>""")
        t = live_fields[live_fields.flare_id == chosen]
        if len(t) and st.button(f"Open the {t.field.iloc[0]} field file", type="primary"):
            st.session_state.field_pick = t.field.iloc[0]
            st.switch_page("views/fields.py")
    with b:
        h = vol[vol.flare_id == chosen]
        if len(h):
            ui.html("<div class='ctitle' style='margin-top:0'>Gas flared per year, million m3</div>")
            st.altair_chart(
                alt.Chart(h.assign(mcm=h.bcm * 1000))
                .mark_bar(color=ui.MARK, cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
                .encode(
                    x=alt.X("year:O", title=None, axis=alt.Axis(labelAngle=0, labelOverlap=True)),
                    y=alt.Y("mcm:Q", title=None),
                    tooltip=["year:O", alt.Tooltip("mcm:Q", title="million m3", format=",.1f")],
                )
                .properties(height=210),
                width="stretch",
                theme=None,
            )
        elif r.level != "platform":
            ui.html('<div class="note">No World Bank volume within 1 km of this flare.</div>')

# ---------------------------------------------------------------- countries
ui.html(
    f"<div class='ctitle'>Gas flared per year by country, billion m3, 2012 to {year}</div>"
    "<div class='note' style='margin:.3rem 0 .4rem'>Each panel has the same scale.</div>"
)
order = countries[countries.year == year].sort_values("flared_bcm", ascending=False).country.tolist()
cols = st.columns(4) + st.columns(4)
top = float(np.ceil(countries.flared_bcm.max() / 2) * 2)
for col, k in zip(cols, order):
    d = countries[countries.country == k]
    with col:
        end = d.iloc[-1]
        ui.html(f"<div style='font-weight:600;margin-top:.4rem'>{k} <span class='note'>{end.flared_bcm:.1f} in {year}</span></div>")
        st.altair_chart(
            alt.Chart(d)
            .mark_area(color=ui.MARK, opacity=0.35, line={"color": ui.MARK, "strokeWidth": 2})
            .encode(
                x=alt.X("year:O", title=None, axis=alt.Axis(values=[2012, 2018, year], labelAngle=0, grid=False)),
                y=alt.Y("flared_bcm:Q", title=None, scale=alt.Scale(domain=[0, top]), axis=alt.Axis(tickCount=3, minExtent=18)),
                tooltip=[
                    "year:O",
                    alt.Tooltip("flared_bcm:Q", title="billion m3", format=".2f"),
                    alt.Tooltip("m3_per_barrel:Q", title="m3 per barrel of oil", format=".1f"),
                ],
            )
            .properties(height=130),
            width="stretch",
            theme=None,
        )
