"""Prospective test report, as pre-registered: PYTHONPATH=src python analysis/prospective_report.py [--as-of YYYY-MM-DD]

Reads the live alarms (data/alerts/alerts.csv, rows not marked backfill), their latest review
(data/alerts/alert_review.csv) and the events found by the quarterly sweep (outage_truth.csv,
found_via = prospective_sweep). Writes data/alerts/prospective.json. Before the final classification date
(31 Mar 2029) the verdict is printed as 'interim', for information only. Amendment 4: the score that counts leaves
out the unit registered as Etame (it is M'Bya); the score as first registered is kept beside it.
"""
import argparse
import json

import pandas as pd

from flarewatch import live, nightly, prospective
from flarewatch.config import DATA

ap = argparse.ArgumentParser()
ap.add_argument("--as-of", default=str(pd.Timestamp.now(tz="UTC").date()))
as_of = pd.Timestamp(ap.parse_args().as_of)
lo, hi = map(pd.Timestamp, prospective.WINDOW)

log = pd.read_csv(DATA / "alerts" / "alerts.csv", parse_dates=["first_alarm", "last_alarm"])
review = pd.read_csv(DATA / "alerts" / "alert_review.csv", parse_dates=["first_alarm", "first_disclosure", "reviewed_on"])
st = prospective.current_status(review)
truth = pd.read_csv(DATA / "reference" / "outage_truth.csv", parse_dates=["start", "end"])
det, passes = live.load_history()
cl, _, all_eps = live.run_alarm(det[det.site_id > 0], passes[["pass_id", "date", "satellite"]].drop_duplicates("pass_id"))
units = {v: k for k, v in nightly.NAMES.items()}


def report(names) -> dict:
    """Score on the given fields, as written in section 7 and amendment 1."""
    live_al = log[(log.logged_on != "backfill") & log.field.isin(names)
                  & (log.first_alarm >= lo) & (log.first_alarm <= min(hi, as_of))]
    al = live_al.merge(st[["unit", "kind", "first_alarm", "status", "lead_days"]], on=["unit", "kind", "first_alarm"], how="left")
    al["status"] = al.status.fillna("pending")
    conf = al[al.status == "confirmed"]

    sweep = truth[(truth.found_via == "prospective_sweep") & truth.field.isin(names) & (truth.kind != "partial")
                  & (truth.start >= lo) & (truth.start <= hi)]
    # distinct events behind the confirmed alarms (any found_via: an after_alarm event can confirm, not count for recall)
    eps = conf.rename(columns={"first_alarm": "start", "last_alarm": "end"})
    ev_conf = 0
    pros = truth[truth.field.isin(names) & (truth.start >= lo - pd.Timedelta(days=30)) & (truth.kind != "partial")]
    for _, e in pros.iterrows():
        k = "rise" if e.kind == "startup" else "drop"
        if ((eps.field == e.field) & (eps.kind == k) & (eps.start <= e.end + pd.Timedelta(days=21))
                & (eps.end >= e.start - pd.Timedelta(days=3))).any():
            ev_conf += 1

    # recall on sweep events; a miss counts against the alarm only if observable (amendment 1: >= 4 clear passes)
    recall = []
    for _, e in sweep.iterrows():
        w0, w1 = e.start - pd.Timedelta(days=3), e.end + pd.Timedelta(days=21)
        k = "rise" if e.kind == "startup" else "drop"
        caught = ((all_eps.field == e.field) & (all_eps.kind == k) & (all_eps.start <= w1) & (all_eps.end >= w0)).any()
        n_clear = int(((cl.unit == units[e.field]) & (cl.date >= w0) & (cl.date <= w1)).sum())
        full_week = e.severity == "full" and (e.end - e.start).days >= 7 and e.field in ("Etame", "Dussafu")
        recall.append({"field": e.field, "start": str(e.start.date()), "caught": bool(caught), "clear_passes": n_clear,
                       "counts_against": bool(full_week and not caught and n_clear >= 4)})
    missed = sum(r["counts_against"] for r in recall)

    n, k = len(al), len(conf)
    pos = int((conf.lead_days > 0).sum())
    return {
        "as_of": str(as_of.date()), "window": list(prospective.WINDOW), "fields": list(names),
        "alarms": n, "status_counts": al.status.value_counts().to_dict(),
        "confirmed": k, "precision": round(k / n, 3) if n else None, "precision_95ci": prospective.clopper_pearson(k, n),
        "chance_precision": prospective.CHANCE, "distinct_events_confirmed": ev_conf, "confirmed_with_positive_lead": pos,
        "sweep_events": recall, "observable_full_stops_missed": missed,
        "verdict": prospective.verdict(n, k, ev_conf, pos, missed),
        "final": bool(as_of >= pd.Timestamp("2029-03-31")),
    }

res = report(prospective.PRIMARY)
res["as_first_registered"] = report(prospective.REGISTERED)
for r in (res, res["as_first_registered"]):
    if not r["final"]:
        r["verdict"] = "interim (" + r["verdict"] + ", for information only)"
(DATA / "alerts" / "prospective.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
