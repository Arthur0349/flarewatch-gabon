"""rule-v1 is frozen: the current code must reproduce every backfilled alarm in data/alerts/alerts.csv.

The backfill was written by rule-v1 on 3 Dec 2026. Any change to the alarm logic (field_passes, alarms,
episodes, site catalog, field names) changes these episodes and fails this test. Episodes ending in the last
two months of the backfill are left out: NRT data appended later can still extend them legitimately.
"""
import pandas as pd

from flarewatch import live
from flarewatch.config import DATA

CUTOFF = "2026-10-01"


def test_current_code_reproduces_rule_v1_backfill():
    det, passes = live.load_history()
    det = det[det.site_id > 0]
    _, _, eps = live.run_alarm(det, passes[["pass_id", "date", "satellite"]].drop_duplicates("pass_id"))
    log = pd.read_csv(DATA / "alerts" / "alerts.csv")
    b = log[(log.logged_on == "backfill") & (log.last_alarm < CUTOFF)]
    e = eps[eps.end < pd.Timestamp(CUTOFF)]
    got = set(zip(e.unit, e.kind, e.start.dt.strftime("%Y-%m-%d"), e.end.dt.strftime("%Y-%m-%d")))
    expected = set(zip(b.unit, b.kind, b.first_alarm, b.last_alarm))
    assert len(expected) > 150
    assert got == expected
