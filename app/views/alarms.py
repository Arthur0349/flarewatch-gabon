"""Live trials and the alarm log."""

import numpy as np
import pandas as pd
import streamlit as st
import ui

from flarewatch import prospective, rule_v2

alerts = ui.read(ui.ALERTS / "alerts.csv", parse_dates=["first_alarm", "last_alarm"])
vnf = ui.read(ui.VNF / "live_alarms.csv", dtype=str)
hashes = {k: ui.read(ui.ALERTS / f"{k}_commitments.csv") for k in ("rule_v2", "rule_v3")}
ui.head("Alarms", "An alarm means a flare is seen far less than usual, or that a dark one lit up. It is a reason to look, not proof of a stop.")
ui.html(
    '<div style="display:grid;gap:.7rem;margin-bottom:1rem">'
    + ui.progress("rule-v3 on ten fields", "2027-01-03", "2027-11-30", "One verdict, January 2028")
    + ui.progress("rule-v1 in Gabon", *prospective.WINDOW, "Verdict by 31 March 2029")
    + "</div>"
)

st.markdown("#### Live alarms")
live = alerts[alerts.logged_on != "backfill"]
rows = [[r.logged_on, r.rule, prospective.UNIT_NAMES.get(r.unit, r.field), r.kind, r.first_alarm, "Public log"] for r in live.itertuples()]
if vnf is not None:
    known = {h for c in hashes.values() if c is not None for h in c.sha256}
    for r in vnf[vnf.rule.isin(["rule-v2", "rule-v3"])].itertuples():
        ok = rule_v2.digest(r.salt, r.unit, r.kind, r.first_alarm, r.rule) == r.sha256 and r.sha256 in known
        rows.append(
            [
                r.logged_on,
                r.rule,
                "Unnamed flare X01" if r.field == "X01" else r.field,
                r.kind,
                pd.Timestamp(r.first_alarm),
                "Hash verified" if ok else "Hash not found",
            ]
        )
if rows:
    t = pd.DataFrame(rows, columns=["Logged", "Rule", "Field", "Signal", "First alarm", "Timestamp"]).sort_values("First alarm", ascending=False)
    t["Signal"] = t.Signal.map({"drop": "Seen far less", "rise": "Lit up"})
    st.dataframe(t, hide_index=True, width="stretch", column_config={"First alarm": st.column_config.DateColumn(format="D MMM YYYY")})
else:
    ui.html('<div class="panel note">No live alarm to show yet.</div>')
n = sum(len(c[c.rule.isin(["rule-v2", "rule-v3"])]) for c in hashes.values() if c is not None)
ui.html(f"""<div class="note" style="margin:.5rem 0 1rem">Nightfire is downloaded by hand once a week. Each alarm is first published as a fingerprint (a SHA-256 hash, {
    n
} so far), which fixes
its date without showing it. {
    "The details follow with each data update, and this page recomputes the hash to prove nothing was changed."
    if vnf is not None
    else "The details will follow with the next data update."
} {ui.link(ui.DOCS + "RULE_V3_LIVE.md", "Rules of the trial")}</div>""")

st.markdown("#### What rule-v1 would have raised in Gabon, 2012 to 2026")
review = prospective.current_status(ui.read(ui.ALERTS / "alert_review.csv")).set_index(["unit", "kind", "first_alarm"])
log = alerts[alerts.logged_on == "backfill"].copy()
keys = list(zip(log.unit, log.kind, log.first_alarm.dt.strftime("%Y-%m-%d")))
log["review"] = [str(review.status.get(k, "not reviewed")).replace("_", " ") for k in keys]
log["lead"] = [review.lead_days.get(k, np.nan) for k in keys]
log.loc[log.unit == "C01", "lead"] = np.nan  # withdrawn: measured against another company's news
log["evidence"] = [review.evidence.get(k, "") for k in keys]
log["field"] = [prospective.UNIT_NAMES.get(u, f) for u, f in zip(log.unit, log.field)]
only = st.toggle("Only alarms that were checked against the news", True)
pick = st.multiselect("Fields", sorted(log.field.dropna().unique()), placeholder="All fields")
v = log[(log.review != "not reviewed") | (not only)]
v = v[v.field.isin(pick)] if pick else v
tone = {"confirmed": ui.VERIFIED, "corroborated": ui.VERIFIED, "partial": ui.GLOW, "false alarm": ui.ALARM}
st.dataframe(
    v.sort_values("first_alarm", ascending=False)
    .assign(kind=v.kind.map({"drop": "Seen far less", "rise": "Lit up"}))[["field", "kind", "first_alarm", "last_alarm", "review", "lead", "evidence"]]
    .style.map(lambda s: f"color:{tone.get(s, ui.MIST)};font-weight:600", subset=["review"]),
    hide_index=True,
    width="stretch",
    height=430,
    column_config={
        "field": "Field",
        "kind": "Signal",
        "first_alarm": st.column_config.DateColumn("First alarm", format="D MMM YYYY"),
        "last_alarm": st.column_config.DateColumn("Last alarm", format="D MMM YYYY"),
        "review": "Check",
        "lead": st.column_config.NumberColumn("Days ahead of the news", format="%d"),
        "evidence": st.column_config.TextColumn("Evidence", width="large"),
    },
)
ui.html(
    "<div class=\"note\">Rebuilt afterwards from past data, so these never count in the live test. M'Bya's alarms were checked against another company's news and those checks "
    f"are withdrawn. {ui.link(ui.DOCS + 'ALARM_REVIEW.md', 'How alarms are checked')}</div>"
)
