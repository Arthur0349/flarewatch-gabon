"""Field board and field file: what the satellites and the official figures say about each watched field."""

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
import ui

from flarewatch import eog_monthly

flares, vol, _, live_fields, stops, output = ui.tables()
rows, until = ui.board()
week = ui.read(ui.VNF / "weekly.csv", parse_dates=["week"])
about = ui.read_json(ui.VNF / "about.json")
names = [r["name"] for r in rows]
TEXT = {"normal": "Flaring", "too faint": "Rarely seen", "cloudy": "Too cloudy to tell", "unseen": "Not seen lately"}
TONE = {"normal": ui.FLAME, "too faint": ui.SKY, "cloudy": ui.SLATE, "alarm": ui.ALARM}

ui.head(
    "Fields",
    "Ten fields are in the 2027 live test: two in Gabon and eight in Nigeria, where the regulator publishes output for each field. Five more are followed in Gabon.",
)

asked = st.query_params.get("field")
if st.session_state.get("field_pick") not in names:
    st.session_state.field_pick = asked if asked in names else "Agbami"
pick = st.pills("Choose a field", names, key="field_pick", help="The first ten are in the live test") or names[0]
st.query_params["field"] = pick
me = next(r for r in rows if r["name"] == pick)


def nightfire_recent(name):
    """(seen, clear passes) over the last four weeks of the Nightfire extract."""
    if week is None:
        return None
    w = week[(week.field == name) & (week.week > week.week.max() - pd.Timedelta(weeks=4))]
    return (int(w.seen.sum()), int(w.clear_passes.sum())) if len(w) else None


def tile(r) -> str:
    state = str(r.get("state", "no data"))
    key = "alarm" if state.startswith("alarm") else state
    seen, n = r.get("seen_28d", 0), r.get("clear_passes_28d", 0)
    if key == "normal" and not seen:      # rule-v1 raises no alarm on so few clear passes, but nothing says it is flaring
        key = "unseen"
    share, tone = (seen / n if n else 0), TONE.get(key, ui.SLATE)
    text = {"alarm: drop": "Alarm: seen far less", "alarm: rise": "Alarm: lit up"}.get(state, TEXT.get(key, state))
    core = ui.WHITEHOT if key in ("normal", "alarm") else "#CFCFCF"
    nf = nightfire_recent(r["name"])
    extra = [x for x in (r.get("output"), f"Nightfire: seen on {nf[0]} of {nf[1]}" if nf else None) if x]
    return f"""<div class="tile {key.replace(" ", "-")}{" sel" if r["name"] == pick else ""}" style="--tone:{tone};--core:{core};--k:{max(0.2, min(1, share * 1.4)):.2f}">
<div class="lamp"></div><div class="tname">{r["name"]}</div><div class="tstate" style="color:{tone}">{text}</div>
<div class="tmeta">{r["country"]}. Seen on {seen} of {n} clear passes, last 28 days</div><div class="tbar"><span style="width:{share:.0%}"></span></div>
{"".join(f'<div class="v2">{x}</div>' for x in extra)}</div>"""


ui.html(f"""<div class="board-head"><div class="bh">Live-test fields</div><span>NASA FIRMS to {ui.day(until)}{
    f", Nightfire to {ui.day(about['data_until'])}" if about else ""
}</span></div>
<div class="board">{"".join(tile(r) for r in rows if r["trial"])}</div>""")
with st.expander("Also followed in Gabon", expanded=not me["trial"]):
    ui.html(f"""<div class="board" style="margin-bottom:.2rem">{"".join(tile(r) for r in rows if not r["trial"])}</div>""")
ui.html(
    '<div class="note" style="margin-bottom:1.2rem">"Rarely seen" means NASA\'s product saw this flare on fewer than 40% of clear passes over the '
    "four months before. It is often just faint, so a change says little. A clear pass is one where enough neighbouring flares were visible.</div>"
)

# ---------------------------------------------------------------- field file
r = flares[flares.flare_id == me["flare_id"]].iloc[0]
level, tone, why = ui.LEVELS[r.level]
lf = live_fields[live_fields.field == pick]
ui.html(f"""<div class="panel"><h4 style="font-size:1.5rem">{pick}</h4><div class="kv"><div>Country</div><div>{r.country}{", " + r.setting if r.setting else ""}</div>
<div>Operator</div><div>{r.operator or "To check"}</div><div>Name of the flare</div><div>{ui.badge(level, tone)} {r.evidence} {ui.link(r.source)}</div>
<div>Checked against</div><div>{lf.checked_against.iloc[0] if len(lf) else "No regular public figure for this field"}</div></div></div>""")

cl, nights = ui.clear_passes(me["country"])
g = cl[cl.unit == me["unit"]]
mine = stops[stops.field == pick].assign(end=lambda d: d.end.fillna(d.start + pd.Timedelta(days=28)))
first = pd.Timestamp("2020-01-01")
span = "Since 2020"
if me["country"] == "Gabon":
    span = st.segmented_control("Period", ["Since 2020", "Since 2012"], default=span) or span
if span == "Since 2012":
    first = pd.Timestamp("2012-01-01")
dom = [first, max(nights.index.max(), output.date.max()) + pd.Timedelta(days=20)]
x = alt.X("date:T", title=None, scale=alt.Scale(domain=dom), axis=alt.Axis(format="%Y", tickCount="year", grid=False))
shown = mine[(mine.end >= dom[0]) & (mine.start <= dom[1])].assign(start=lambda d: d.start.clip(lower=dom[0]), end=lambda d: d.end.clip(upper=dom[1]))
bands = (
    alt.Chart(shown)
    .mark_rect(color=ui.GLOW, opacity=0.28)
    .encode(
        x=alt.X("start:T", scale=alt.Scale(domain=dom), title=None),
        x2="end:T",
        tooltip=[
            alt.Tooltip("cause:N", title="Documented stop"),
            alt.Tooltip("start:T", title="From", format="%-d %b %Y"),
            alt.Tooltip("end:T", title="To", format="%-d %b %Y"),
        ],
    )
)


def panel(title, chart, height=170):
    ui.html(f"<div class='ctitle'>{title}</div>")
    st.altair_chart(alt.layer(*([bands] if len(shown) else []), chart).properties(height=height), width="stretch", theme=None)


out = output[output.field == pick]
if len(out):
    panel(
        "Official output, thousand barrels a day (Nigeria's regulator, monthly)",
        alt.Chart(out)
        .mark_line(color=ui.TEXT, strokeWidth=2, interpolate="step-after")
        .encode(
            x=x,
            y=alt.Y("kbd:Q", title=None),
            tooltip=[
                alt.Tooltip("date:T", title="Month", format="%b %Y"),
                alt.Tooltip("kbd:Q", title="Thousand barrels a day", format=".1f"),
                alt.Tooltip("share:Q", title="Against the six months before", format=".0%"),
            ],
        ),
    )

pct = alt.Y("share:Q", title=None, scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%", tickCount=3))
if week is not None and pick in set(week.field):
    w = week[week.field == pick].sort_values("week").set_index("week")[["seen", "clear_passes"]]
    w = w.reindex(pd.date_range(w.index.min(), w.index.max(), freq="7D"), fill_value=0).rolling(4, min_periods=1).sum()
    w = w.assign(share=(w.seen / w.clear_passes).where(w.clear_passes >= 4), date=w.index + pd.Timedelta(days=6)).reset_index(drop=True)
    w = w[w.date >= dom[0]]
    panel(
        "How often the flare was seen, Nightfire (share of clear passes, four-week average)",
        alt.Chart(w)
        .mark_line(color=ui.MARK, strokeWidth=2)
        .encode(
            x=x,
            y=pct,
            tooltip=[
                alt.Tooltip("date:T", title="Four weeks to", format="%-d %b %Y"),
                alt.Tooltip("share:Q", title="Seen", format=".0%"),
                alt.Tooltip("clear_passes:Q", title="Clear passes"),
            ],
        ),
        150,
    )

m = g.assign(date=g.date.dt.to_period("M").dt.to_timestamp()).groupby("date").detected.agg(["sum", "size"])
if len(m):
    m = m.reindex(pd.date_range(m.index.min(), m.index.max(), freq="MS"), fill_value=0)
    m = m.assign(share=(m["sum"] / m["size"]).where(m["size"] >= 4), passes=m["size"]).reset_index(names="date")
    m = m[m.date >= dom[0]]
    panel(
        "How often the flare was seen, NASA FIRMS (share of clear passes, by month)",
        alt.Chart(m)
        .mark_line(color=ui.BLUE, strokeWidth=2, point=alt.OverlayMarkDef(size=18, color=ui.BLUE))
        .encode(
            x=x,
            y=pct,
            tooltip=[
                alt.Tooltip("date:T", title="Month", format="%b %Y"),
                alt.Tooltip("share:Q", title="Seen", format=".0%"),
                alt.Tooltip("passes:Q", title="Clear passes"),
            ],
        ),
        150,
    )
if len(shown):
    ui.html(
        f'<div class="legend"><span><i style="background:{ui.GLOW};opacity:.5;border-radius:2px"></i>Documented stop</span>'
        "<span>A gap in a line: fewer than four clear passes.</span></div>"
    )

# night strip
back = st.select_slider("Nights shown below", [60, 120, 180, 365], value=120)
end = nights.index.max()
days = pd.DataFrame(index=pd.date_range(end - pd.Timedelta(days=back - 1), end))
s = g.groupby("date").detected.any().reindex(days.index)
days["view"] = np.select([s.eq(True), s.eq(False), nights.reindex(days.index).fillna(0) > 0], ["Flare seen", "Clear, no flare", "Cloudy"], "No pass")
days = days.reset_index(names="date").assign(next=lambda d: d.date + pd.Timedelta(days=1))
SHADES = {"Flare seen": ui.MARK, "Clear, no flare": "#5A5A5A", "Cloudy": "#262626", "No pass": "#0E0E0E"}
ui.html(f"<div class='ctitle'>Last {back} nights on NASA FIRMS</div>")
st.altair_chart(
    alt.Chart(days)
    .mark_rect(stroke=ui.NIGHT, strokeWidth=0.6)
    .encode(
        x=alt.X("date:T", title=None, axis=alt.Axis(format="%-d %b", tickCount=7, grid=False, domain=False, ticks=False)),
        x2="next:T",
        color=alt.Color("view:N", legend=None, scale=alt.Scale(domain=list(SHADES), range=list(SHADES.values()))),
        tooltip=[alt.Tooltip("date:T", title="Night", format="%-d %b %Y"), alt.Tooltip("view:N", title="View")],
    )
    .properties(height=52),
    width="stretch",
    theme=None,
)
ui.html(
    '<div class="legend">'
    + "".join(f'<span><i style="background:{c};border-radius:2px;border:1px solid {ui.LINE}"></i>{k}</span>' for k, c in SHADES.items())
    + "</div>"
)

if me["country"] == "Gabon":
    ids = eog_monthly.sites().query("complex == @me['unit']").site_id.tolist()
    eog = eog_monthly.monthly()
    eog = eog[eog.site_id.isin(ids)].groupby("month").mean_rh_mw.sum().reset_index(name="heat")
    eog["date"] = eog.month.dt.to_timestamp()
    eog = eog[eog.date >= dom[0]]
    if len(eog):
        panel(
            "Flare heat, megawatts (Earth Observation Group, monthly, to May 2024)",
            alt.Chart(eog)
            .mark_line(color=ui.MARK, strokeWidth=2)
            .encode(
                x=x, y=alt.Y("heat:Q", title=None), tooltip=[alt.Tooltip("date:T", title="Month", format="%b %Y"), alt.Tooltip("heat:Q", title="MW", format=".1f")]
            ),
            150,
        )
    t = ui.read(ui.TRUTH / "production_quarterly.csv", parse_dates=["period_start", "period_end"])
    t = t[t.field.str.startswith(pick)].assign(bopd=lambda d: d.gross_bopd.fillna(d.value) / 1000, date=lambda d: d.period_start)
    if len(t):
        panel(
            "Reported output, thousand barrels a day (operator reports)",
            alt.Chart(t)
            .mark_rule(color=ui.TEXT, strokeWidth=3)
            .encode(
                x=x,
                x2="period_end:T",
                y=alt.Y("bopd:Q", title=None),
                tooltip=[
                    alt.Tooltip("date:T", title="From", format="%b %Y"),
                    alt.Tooltip("bopd:Q", title="Thousand barrels a day", format=".1f"),
                    alt.Tooltip("basis:N", title="Basis"),
                ],
            ),
            150,
        )

if len(mine):
    ui.html(f"<div class='ctitle' style='margin-bottom:.5rem'>Documented stops at {pick}</div>")
    st.dataframe(
        mine.sort_values("start", ascending=False).fillna({"official_monthly_output": "", "note": ""})[
            ["start", "end", "cause", "official_monthly_output", "note", "source"]
        ],
        hide_index=True,
        width="stretch",
        column_config={
            "start": st.column_config.DateColumn("From", format="D MMM YYYY"),
            "end": st.column_config.DateColumn("To", format="D MMM YYYY"),
            "cause": "Cause",
            "official_monthly_output": st.column_config.TextColumn("Official output", width="medium"),
            "note": "Note",
            "source": st.column_config.LinkColumn("Source", display_text="Open"),
        },
    )
elif not me["trial"]:
    ui.html('<div class="note">No documented stop for this field.</div>')
