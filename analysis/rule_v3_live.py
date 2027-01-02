"""rule-v3 live, from 3 Jan 2027. Registration: docs/RULE_V3_LIVE.md.

    PYTHONPATH=src:analysis python analysis/rule_v3_live.py        # after each download session, like rule-v2

Same rule, flares and satellite as the test it passed (docs/RULE_V3.md). New alarms go to a local log; only their hashes are
public. The log and what this prints hold alarm dates built from nightly VNF data: keep them private.
"""
import sys
from datetime import datetime, timezone

import pandas as pd
import rule_v3_test as t

from flarewatch import rule_v2, rule_v3
from flarewatch.config import DATA

LIVE_FROM = pd.Timestamp("2027-01-03")             # only alarms first raised on or after this night are logged
HISTORY_FROM = pd.Timestamp("2026-06-01")          # fixed, so that a run never changes earlier alarms: 216 days of history
LOCAL_LOG = rule_v2.RAW / "rule_v3_alerts.csv"     # not committed: unit, dates, salt
COMMITS = DATA / "alerts" / "rule_v3_commitments.csv"
SCORED = {"Gabon": {"C28": "Dussafu", "C11": "Ezanga"},
          "Nigeria": ["Agbami", "Erha", "Bonga", "Usan", "Abo", "Yoho", "Akpo", "EA"]}


def run(raw=None, s=None) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """(live drop episodes of every flare, passes, {(area, unit): name})."""
    s = s or t.sites()
    t.FIRST, t.LAST = HISTORY_FROM, pd.Timestamp("2100-01-01")     # the loader of the test, on other nights
    dets, passes = t.load(s, raw)
    names = {(a, r.unit): r.field for a, x in s.items() for r in x.itertuples() if r.field}
    names |= {("Gabon", u): n for u, n in SCORED["Gabon"].items()}
    out = [e.assign(area=a) for a, (e, _) in t.runs(dets, passes, s, rule_v3.RULE).items() if len(e)]
    e = pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["unit", "kind", "start", "end", "area"])
    return e[pd.to_datetime(e.start) >= LIVE_FROM].reset_index(drop=True), passes, names


def is_scored(area, name) -> bool:
    return name in (SCORED[area].values() if area == "Gabon" else SCORED.get(area, []))


def main() -> int:
    eps, passes, names = run()
    if passes.empty:
        print("No NOAA-20 night found.")
        return 1
    n = rule_v2.log_new(eps, datetime.now(timezone.utc).date().isoformat(), LOCAL_LOG, COMMITS, rule=rule_v3.RULE)
    print(f"rule-v3: {len(passes)} NOAA-20 nights, data to {passes.date.max().date()}. {n} new alarm(s) logged, "
          f"{len(eps)} since {LIVE_FROM.date()}.")
    for e in eps.sort_values("start").itertuples():
        name = names.get((e.area, e.unit), "")
        print(f"  {name or e.unit:10s} {e.area:8s} {e.start.date()} to {e.end.date()}{'' if is_scored(e.area, name) else '  (not scored)'}")
    if n:
        print(f"Commit {COMMITS.relative_to(DATA.parent)}: it timestamps the alarms without revealing them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
