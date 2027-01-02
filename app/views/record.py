"""Every test of every alarm rule, the failures first."""

import pandas as pd
import streamlit as st
import ui

from flarewatch import fields

ui.head(
    "Track record",
    "Four alarm rules were tested on stops already known. Three did not prove themselves. The fourth passed a test "
    "written and published before its data was downloaded, and is now on trial live.",
)


def test(name, verdict, tone, lines, doc):
    return (
        f'<div class="panel"><h4>{name}</h4><div class="verdict" style="color:{tone}">{verdict}</div>'
        + "".join(f'<div class="note" style="margin-bottom:.35rem">{x}</div>' for x in lines)
        + f"{ui.link(ui.DOCS + doc, 'Full protocol and result')}</div>"
    )


ui.html(
    '<div class="cards tests">'
    + "".join(
        [
            test(
                "rule-v1, NASA data",
                "Not better than luck",
                ui.GLOW,
                ["Caught <b>2 of 13</b> known events in Gabon.", "Luck could do as well (p = 0.15)."],
                "CORRECTION_ETAME.md",
            ),
            test(
                "Cloud-aware, NASA data",
                "Failed, dropped",
                ui.ALARM,
                ["Caught <b>0 of 5</b> known events in Gabon.", "All 3 of its alarms matched nothing."],
                "CLOUD_RULE.md",
            ),
            test(
                "rule-v2, Nightfire",
                "Failed by one alarm",
                ui.ALARM,
                ["Caught <b>5 of 8</b> stops in Nigeria and Gabon.", "12 of its 17 alarms matched nothing."],
                "NIGHTFIRE_BACKTEST.md",
            ),
            test(
                "rule-v3, Nightfire",
                "Passed, now on live trial",
                ui.VERIFIED,
                ["Caught <b>7 of 8</b> stops in four countries. Chance would catch 1.4.", "8 of its 15 alarms matched nothing known."],
                "RULE_V3.md",
            ),
        ]
    )
    + "</div>"
)

ui.html(f"""<div class="panel" style="line-height:1.6"><h4>What rule-v3's pass means, and what it does not</h4>
<div style="color:{ui.TEXT}">It sees stops. Seven in eight is far beyond chance (under 0.01%).<br>
It is often late. Alarms came three to seven weeks after the stop began, and most of these stops were planned and announced.<br>
It is sometimes early. Three of the seven alarms came about three weeks before the first free public information found afterwards. Paid news services were not
searched, so this is a lead, not proof of an edge.<br>
Half its alarms match nothing known, in a period picked because it was full of stops. Expect a lower share in normal use.</div></div>""")

past = ui.read(ui.VNF / "past_alarms.csv", parse_dates=["first_alarm", "last_alarm", "stop_start", "stop_end"])
if past is not None:
    st.markdown("#### Every alarm of the two Nightfire tests")
    rule = st.segmented_control("Rule", ["rule-v3", "rule-v2"], default="rule-v3", label_visibility="collapsed") or "rule-v3"
    p = past[past.rule == rule].sort_values("first_alarm")
    p = p.assign(result=p.stop_start.notna().map({True: "Matches a known stop", False: "Nothing known"}), late=(p.first_alarm - p.stop_start).dt.days)
    st.dataframe(
        p[["field", "country", "first_alarm", "last_alarm", "result", "stop_start", "late"]].style.map(
            lambda v: f"color:{ui.VERIFIED if v.startswith('Matches') else ui.MIST};font-weight:600", subset=["result"]
        ),
        hide_index=True,
        width="stretch",
        column_config={
            "field": "Field",
            "country": "Country",
            "first_alarm": st.column_config.DateColumn("First alarm", format="D MMM YYYY"),
            "last_alarm": st.column_config.DateColumn("Last alarm", format="D MMM YYYY"),
            "result": "Result",
            "stop_start": st.column_config.DateColumn("Stop began", format="D MMM YYYY"),
            "late": st.column_config.NumberColumn("Days after the stop began", format="%d"),
        },
    )
    ui.html('<div class="note">Some start dates are only known to the month, so the delay is approximate.</div>')

st.markdown("#### rule-v1 in Gabon, event by event")
ui.html(f"""<div class="panel note" style="color:{ui.TEXT};line-height:1.55"><b>Correction, 2 Jan 2027:</b> four flares first published as Etame (Vaalco) are M'Bya (Perenco).
Alarms on them had been checked against the wrong company's news, so those hits are withdrawn. {ui.link(ui.DOCS + "CORRECTION_ETAME.md", "What went wrong")}</div>""")
events = fields.events()
caught, scored = fields.score_summary()
res = events[events.scored | events.result.eq("Withdrawn")].sort_values("date")
res = res.assign(lead=[f"{d / 7:.0f} weeks ahead" if pd.notna(d) and d >= 7 else "" if pd.isna(d) else "None" for d in res.lead_days])
tone = {
    "Caught": ui.VERIFIED,
    "Right direction": ui.VERIFIED,
    "Probable": ui.GLOW,
    "Seen, no alarm": ui.GLOW,
    "Wrong direction": ui.ALARM,
    "Missed": ui.ALARM,
    "Withdrawn": ui.SLATE,
}
ui.html("<div style='height:.6rem'></div>")
st.dataframe(
    res[["event", "satellite", "result", "lead"]].style.map(lambda v: f"color:{tone.get(v, ui.MIST)};font-weight:600", subset=["result"]),
    hide_index=True,
    width="stretch",
    column_config={
        "event": st.column_config.TextColumn("Event", width="large"),
        "satellite": st.column_config.TextColumn("What the satellite showed", width="large"),
        "result": "Result",
        "lead": "Lead on the announcement",
    },
)
ui.html(
    f'<div class="note">This hand-made list mixes monthly and nightly readings ({caught} of {scored} caught). The strict count for the nightly alarm is the 2 of 13 above.</div>'
)
