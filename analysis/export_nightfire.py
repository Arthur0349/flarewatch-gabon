"""Public extract of the Nightfire work: weekly sightings and alarm dates on the scored fields. Run on the computer that holds the files.

    PYTHONPATH=src:analysis python analysis/export_nightfire.py          # after each download session

Publication is under review with EOG (docs/NIGHTFIRE.md). Nightly files and detections still stay local. What becomes public, in data/nightfire/:
  weekly.csv       per scored field and week: clear passes, passes with the flare seen. NOAA-20, 1,400 K and above, rule-v3's own reading.
  past_alarms.csv  drop alarms of the two tests on past nights, with the documented stop each one matches, if any. Written once.
  live_alarms.csv  rule-v2 alarms in Gabon and rule-v3 alarms on its ten scored fields, each with its salt: anyone can recompute
                   the hash committed when the alarm was logged.
Nothing is rescored. past_alarms.csv is refused if its totals differ from the published ones.
"""
import json
import re
import sys

import nightfire_backtest as b
import pandas as pd
import rule_v3_live as lv
import rule_v3_test as t

from flarewatch import nightly, prospective, rule_v2, rule_v3
from flarewatch.config import DATA

OUT = DATA / "nightfire"
PUBLISHED = {"rule-v2": (17, 5), "rule-v3": (15, 7)}                       # alarms, matching a stop: docs of the two tests
TEST = (t.FIRST, t.LAST)
SINCE = pd.Timestamp("2025-02-01")
FIELDS = ["Dussafu", "Ezanga", *lv.SCORED["Nigeria"]]
ALARM_COLS = ["rule", "test", "field", "country", "first_alarm", "last_alarm", "stop_start", "stop_end"]


# ---------------------------------------------------------------- weekly sightings
def unit_names(s) -> dict:
    """{(area, unit): field} for the ten fields of the live trial."""
    names = {(a, r.unit): r.field for a, x in s.items() for r in x.itertuples() if r.field}
    names |= {("Gabon", u): n for u, n in lv.SCORED["Gabon"].items()}
    return {k: n for k, n in names.items() if n in FIELDS}


def weekly(dets, passes, s) -> pd.DataFrame:
    """Weeks start on Monday. Weeks without a clear pass are left out: nothing could be seen."""
    names, out = unit_names(s), []
    for a, d in dets.items():
        d = d[d.temp_k >= rule_v3.MIN_TEMP_K][["site_id", "pass_id", "date"]].drop_duplicates()
        cl = rule_v3.field_passes(d, passes, s[a])
        cl = cl.assign(field=[names.get((a, u)) for u in cl.unit]).dropna(subset=["field"])
        out.append(cl.assign(week=cl.date - pd.to_timedelta(cl.date.dt.dayofweek, unit="D")))
    c = pd.concat(out, ignore_index=True)
    c = c.groupby(["field", "week"]).detected.agg(clear_passes="size", seen="sum").reset_index()
    return c.assign(week=c.week.dt.strftime("%Y-%m-%d"), seen=c.seen.astype(int))


# ---------------------------------------------------------------- past alarms
def match_stops(alarms, events) -> pd.DataFrame:
    """Attach the stop each alarm matches, with the tests' own window (3 days before to 21 days after). events: field, start, end."""
    rows = []
    for r in alarms.itertuples():
        e = next((e for e in events.itertuples() if e.field == r.field and b.window(e)[0] <= r.start <= b.window(e)[1]), None)
        rows.append([f"{r.start:%Y-%m-%d}", f"{r.end:%Y-%m-%d}", f"{e.start:%Y-%m-%d}" if e else "", f"{e.end:%Y-%m-%d}" if e else ""])
    return alarms.reset_index(drop=True).join(pd.DataFrame(rows, columns=ALARM_COLS[4:]))


def v2_from_report(text) -> pd.DataFrame:
    """rule-v2's drops from the saved scoring report: its first section, 'Gabon, all drops: Dussafu 2025-08-17 to 2025-09-20; ...'."""
    first = text.split("== rule-v2-1400k")[0]
    rows = [(f, country, pd.Timestamp(x), pd.Timestamp(y)) for country, line in re.findall(r"^(\w+), all drops: (.*)$", first, re.M)
            for f, x, y in re.findall(r"(\w+) (\d{4}-\d\d-\d\d) to (\d{4}-\d\d-\d\d)", line)]
    return pd.DataFrame(rows, columns=["field", "country", "start", "end"])


def v3_alarms(dets, passes, s) -> pd.DataFrame:
    """rule-v3's drops on the fields that decided its test."""
    out = []
    for a, (d, _) in t.runs(dets, passes, s, rule_v3.RULE).items():
        x = s[a][s[a].role == "scored"]
        name = dict(zip(x.unit, x.field))
        d = d[d.unit.isin(name) & d.start.between(t.SCORE_FROM, TEST[1])] if len(d) else d
        out += [(name[r.unit], "Equatorial Guinea" if name[r.unit] == "Zafiro" else a, r.start, r.end) for r in d.itertuples()]
    return pd.DataFrame(out, columns=["field", "country", "start", "end"])


def past(v2, v3) -> pd.DataFrame:
    ev2 = pd.read_csv(b.EVENTS, parse_dates=["start", "end"])
    ev3 = pd.read_csv(t.EVENTS, parse_dates=["start", "end"]).query("role == 'scored'")
    out = []
    for rule, a, ev, period in (("rule-v2", v2, ev2, "2025-2026"), ("rule-v3", v3, ev3, "2022-2024")):
        m = match_stops(a, ev).assign(rule=rule, test=period)
        got = (len(m), int((m.stop_start != "").sum()))
        if got != PUBLISHED[rule]:
            raise SystemExit(f"{rule}: {got[0]} alarms, {got[1]} matching, but {PUBLISHED[rule]} were published. Nothing written: tell Claude.")
        out.append(m)
    return pd.concat(out, ignore_index=True)[ALARM_COLS].sort_values(["rule", "first_alarm"])


# ---------------------------------------------------------------- live alarms
def live(s, v2_log=rule_v2.LOCAL_LOG, v3_log=lv.LOCAL_LOG) -> tuple[pd.DataFrame, int]:
    """(alarms with their salt, number of logged alarms on flares outside the trial). Every hash is checked before it is written."""
    names, out, others = {u: n for (_, u), n in unit_names(s).items()}, [], 0
    for path in (v2_log, v3_log):
        if not path.exists():
            continue
        d = pd.read_csv(path, dtype=str)
        bad = [r.sha256 for r in d.itertuples() if rule_v2.digest(r.salt, r.unit, r.kind, r.first_alarm, r.rule) != r.sha256]
        if bad:
            raise SystemExit(f"{path.name}: {len(bad)} line(s) do not give their own hash. Nothing written: tell Claude.")
        if path == v3_log:
            keep = d.unit.isin(names)
            others += int((~keep).sum())
            d = d[keep].assign(field=lambda x: x.unit.map(names))
        else:
            d = d.assign(field=[{**nightly.NAMES, **prospective.UNIT_NAMES}.get(u, u) for u in d.unit])
        out.append(d)
    cols = ["logged_on", "rule", "field", "unit", "kind", "first_alarm", "last_alarm", "salt", "sha256"]
    return (pd.concat(out, ignore_index=True)[cols] if out else pd.DataFrame(columns=cols)), others


def main() -> int:
    OUT.mkdir(exist_ok=True)
    s, old = t.sites(), OUT / "past_alarms.csv"
    frames = []
    if not old.exists():
        print("First run: reading the 2022-2024 nights too. This takes a few minutes.", flush=True)
        t.FIRST, t.LAST = TEST
        dets, passes = t.load(s)
        frames.append(weekly(dets, passes, s))
        past_alarms = past(v2_from_report(b.RESULT.read_text()), v3_alarms(dets, passes, s))
    else:
        w = pd.read_csv(OUT / "weekly.csv")
        frames.append(w[w.week < f"{SINCE - pd.Timedelta(days=SINCE.dayofweek):%Y-%m-%d}"])
        past_alarms = None
    t.FIRST, t.LAST = SINCE, pd.Timestamp("2100-01-01")
    dets, passes = t.load(s)
    t.FIRST, t.LAST = TEST
    frames.append(weekly(dets, passes, s))
    alarms, others = live(s)
    w = pd.concat(frames, ignore_index=True).sort_values(["field", "week"])
    w.to_csv(OUT / "weekly.csv", index=False)
    if past_alarms is not None:
        past_alarms.to_csv(old, index=False)
    alarms.to_csv(OUT / "live_alarms.csv", index=False)
    until = passes.date.max()
    (OUT / "about.json").write_text(json.dumps({"data_until": f"{until:%Y-%m-%d}", "passes": int(len(passes)),
                                                "rule_v3_alarms_outside_trial": others}, indent=1) + "\n")
    print(f"Nightfire extract to {until:%d %b %Y}: {len(w)} field-weeks, {len(pd.read_csv(old))} past alarms, {len(alarms)} live alarms.")
    print("Commit data/nightfire: weekly totals and alarms only, no nightly file.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
