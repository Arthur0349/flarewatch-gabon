"""rule-v3 and its test, on synthetic data only (VNF files are licensed and never committed)."""
import importlib.util
import sys

import numpy as np
import pandas as pd

from flarewatch import rule_v2, rule_v3
from flarewatch.config import ROOT

sys.path.insert(0, str(ROOT / "analysis"))


def _module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "analysis" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


t, d3 = _module("rule_v3_test"), _module("rule_v3_design")
T = pd.Timestamp
AREAS = ("Nigeria", "Angola", "Gabon")


def _world(seed=1, stop=None, haze=False):
    """20 flares close together, one pass a night. haze: from day 200 every flare is seen half as often."""
    r = np.random.default_rng(seed)
    days = pd.date_range("2022-04-06", periods=330)
    s = pd.DataFrame({"site_id": range(20), "lat": 4 + r.random(20), "lon": 5 + r.random(20), "unit": [f"U{i}" for i in range(20)]})
    see = r.random((330, 20)) < .85
    if haze:
        see[200:] &= r.random((130, 20)) < .5
    if stop:
        see[stop:stop + 40, 0] = False
    i, j = np.nonzero(see)
    det = pd.DataFrame({"site_id": j, "date": days[i]})
    det["pass_id"] = det.date.dt.strftime("%Y-%m-%d") + "_N20"
    return det, pd.DataFrame({"date": days, "satellite": "N20", "pass_id": days.strftime("%Y-%m-%d") + "_N20"}), s


def test_catches_a_stop_and_waits_seven_days():
    det, ps, s = _world(stop=220)
    cl, e = rule_v3.run(det, ps, s)
    e = e[e.unit == "U0"]
    assert len(e) == 1 and 6 <= (e.start.iloc[0] - ps.date[220]).days <= 25
    first = rule_v3.haze_alarms(cl).query("unit == 'U0'").date.min()
    assert (e.start.iloc[0] - first).days >= rule_v3.HOLD - 1


def test_haze_over_every_flare_raises_fewer_drops_than_rule_v2():
    det, ps, s = _world(haze=True)
    _, _, e2 = rule_v2.run(det, ps, s)
    _, e3 = rule_v3.run(det, ps, s)
    assert (e2.kind == "drop").sum() >= 5 and len(e3) <= 1


def test_is_the_version_the_design_script_chose():
    det, ps, s = _world(stop=220, haze=True)
    a = d3.drops(d3.field_passes(det, ps, s), True, True)
    b = rule_v3.run(det, ps, s)[1]
    pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True))
    table = pd.DataFrame({"variant": ["rule-v2", "haze+hold", "haze+hot+hold"], "changes": [0, 2, 3], "caught": [5, 5, 5],
                          "ctl_per_1000d": [5.21, 2.01, 1.77]})
    assert d3.choose(table) == "haze+hot+hold"


def test_no_detection_at_all_is_not_an_error():
    _, ps, s = _world()
    cl, e = rule_v3.run(pd.DataFrame(columns=["site_id", "pass_id", "date"]), ps, s)
    assert cl.empty and e.empty


def test_settings_and_events_are_the_registered_ones():
    assert rule_v3.P == rule_v2.PARAMS and (rule_v3.HOLD, rule_v3.MIN_TEMP_K) == (7, 1400)
    assert len(t.planned()) == 817 and (t.SCORE_FROM - t.FIRST).days == 148
    ev = pd.read_csv(t.EVENTS, parse_dates=["start", "end"])
    assert (ev.role == "scored").sum() == 9 and set(ev[ev.role == "info"].field) == {"Etame", "Dussafu"}
    assert (ev.start >= t.SCORE_FROM).all() and (ev.end + pd.Timedelta(days=t.b.POST) <= t.LAST)[ev.field != 'Dussafu'].all()


def _score(caught, wide=()):
    """9 stops, 40 compared flares per area. rule-v2 raises 20 drops on them per area, rule-v3 raises `wide`."""
    ev = pd.read_csv(t.EVENTS, parse_dates=["start", "end"])
    days = pd.date_range(t.SCORE_FROM, t.LAST)
    s, r3, r2 = {}, {}, {}
    for a in AREAS:
        f = list(dict.fromkeys(ev[ev.area == a].field))
        role = {e.field: e.role for e in ev[ev.area == a].sort_values("role").itertuples()}
        s[a] = pd.DataFrame({"unit": [*f, *(f"C{i}" for i in range(40))], "field": [*f, *[""] * 40], "role": [*(role[x] for x in f), *[""] * 40]})
        dd = pd.DataFrame([(u, d) for u in s[a].unit for d in days], columns=["unit", "date"])
        hit = [(e.field, e.start + pd.Timedelta(days=9)) for e in ev[(ev.area == a) & (ev.role == "scored")].head(caught).itertuples()]
        old = [(f"C{i}", T("2023-07-10")) for i in range(20)]
        r3[a] = (pd.DataFrame([*hit, *wide], columns=["unit", "start"]).astype({"start": "datetime64[ns]"}), dd)
        r2[a] = (pd.DataFrame(old, columns=["unit", "start"]), dd)
    return t.score(ev, r3, r2, s)


def test_verdicts():
    few = [(f"C{i}", T("2023-07-10")) for i in range(4)]
    r = _score(9, few)
    assert r["verdict"] == "PASS" and r["observable"] == r["caught"] == r["matched"] == 9 and round(r["ratio"], 2) == .2
    assert _score(1, few)["verdict"] == "FAIL"                                             # misses most stops
    many = [(f"C{i}", T("2023-07-10")) for i in range(11)]
    r = _score(9, many)
    assert r["verdict"] == "FAIL" and r["marks"] == (True, True, False)                     # too many false drops
    assert "ratio 0.55" in t.report(r)


def test_check_counts_missing_and_absent_nights(tmp_path):
    (tmp_path / "VNF_j01_d20220406_noaa_v30-ez.csv.gz").write_bytes(b"")
    (tmp_path / "absent_on_eog.txt").write_text("j01_20220407\nj02_20220408\nj01_20250101\n")
    missing, absent = t.check(tmp_path)
    assert absent == [T("2022-04-07")] and len(missing) == 815
