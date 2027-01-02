"""Forty dated stops: the list any alarm can be tested against."""

import altair as alt
import pandas as pd
import streamlit as st
import ui

_, _, _, _, stops, _ = ui.tables()
ui.head(
    "Past stops",
    f"{len(stops)} times a West African field stopped or cut its output between 2020 and 2026, each with dates and a source. "
    "An alarm is only as good as the list it is tested against, so this one is open: reuse it, or send a correction on GitHub.",
)
KIND = {"planned": ("Planned", ui.BLUE), "unplanned": ("Unplanned", ui.MARK), "unknown": ("No explanation found", ui.SLATE)}
c1, c2 = st.columns(2)
where = c1.pills("Country", sorted(stops.country.unique()), selection_mode="multi")
kind = c2.pills("Cause", [v[0] for v in KIND.values()], selection_mode="multi")
d = stops.assign(Cause=stops.type.map({k: v[0] for k, v in KIND.items()}))
d = d[(d.country.isin(where) if where else True) & (d.Cause.isin(kind) if kind else True)] if (where or kind) else d
ui.cards(
    [
        (len(d), "stops"),
        (d.field.nunique(), "fields"),
        (int((d.type == "planned").sum()), "planned maintenance or similar"),
        (int((d.type == "unknown").sum()), "without a public explanation"),
    ]
)
if len(d):
    ui.html('<div class="legend">' + "".join(f'<span><i style="background:{c};border-radius:2px"></i>{n}</span>' for n, c in KIND.values()) + "</div>")
    bar = d.assign(
        shown_end=d.end.fillna(d.start + pd.Timedelta(days=28)).clip(lower=d.start + pd.Timedelta(days=14)), until=d.end.dt.strftime("%-d %b %Y").fillna("not given")
    )
    order = d.sort_values(["country", "field"]).field.unique().tolist()
    st.altair_chart(
        alt.Chart(bar)
        .mark_bar(height=11, cornerRadius=3)
        .encode(
            x=alt.X("start:T", title=None, axis=alt.Axis(format="%Y", tickCount="year")),
            x2="shown_end:T",
            y=alt.Y("field:N", title=None, sort=order, axis=alt.Axis(labelLimit=160)),
            color=alt.Color(
                "Cause:N", title=None, scale=alt.Scale(domain=[v[0] for v in KIND.values()], range=[v[1] for v in KIND.values()]), legend=None
            ),
            tooltip=[
                "field:N",
                "country:N",
                alt.Tooltip("start:T", title="from", format="%-d %b %Y"),
                alt.Tooltip("until:N", title="to"),
                "cause:N",
                "date_precision:N",
            ],
        )
        .properties(height=26 * len(order) + 60),
        width="stretch",
        theme=None,
    )
    st.dataframe(
        d.sort_values("start", ascending=False).fillna({"official_monthly_output": "", "note": ""})[
            ["country", "field", "start", "end", "date_precision", "size", "cause", "official_monthly_output", "note", "source"]
        ],
        hide_index=True,
        width="stretch",
        height=460,
        column_config={
            "country": "Country",
            "field": "Field",
            "start": st.column_config.DateColumn("From", format="D MMM YYYY"),
            "end": st.column_config.DateColumn("To", format="D MMM YYYY"),
            "date_precision": "Dates known to",
            "size": "Size",
            "cause": "Cause",
            "official_monthly_output": st.column_config.TextColumn("Official output", width="medium"),
            "note": "Note",
            "source": st.column_config.LinkColumn("Source", display_text="Open"),
        },
    )
else:
    ui.html('<div class="panel note">No stop matches these choices.</div>')
ui.html(
    '<div class="note">Short stops are drawn two weeks wide so that they stay visible. "Usual" output is the median of the surrounding months. The list is not '
    "complete: it holds the stops that operators, regulators or the press reported, and those that stand out in Nigeria's official monthly figures.</div>"
)
