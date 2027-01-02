"""analysis/nightfire_backtest.py on synthetic data only (VNF files are licensed and never committed)."""
import gzip
import importlib.util

import numpy as np
import pandas as pd
import pytest

from flarewatch import nightly, rule_v2
from flarewatch.config import ROOT

spec = importlib.util.spec_from_file_location("nightfire_backtest", ROOT / "analysis" / "nightfire_backtest.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
T = pd.Timestamp
SCORED = {"Nigeria": {f"S{i}": f"Field {i}" for i in range(8)}}
CONTROLS = [f"C{i}" for i in range(40)]


def _runs(drops):
    days = pd.date_range(b.SCORE_FROM, b.LAST)
    d = pd.DataFrame(drops, columns=["unit", "start", "end"])
    d[["start", "end"]] = d[["start", "end"]].apply(pd.to_datetime)
    units = [*SCORED["Nigeria"], *CONTROLS]
    return {"Nigeria": (d, pd.DataFrame([(u, x) for u in units for x in days], columns=["unit", "date"]))}


def _events():
    s = pd.to_datetime([f"2026-0{m}-10" for m in (6, 7, 8, 9)] * 2)
    return pd.DataFrame({"country": "Nigeria", "unit": [f"S{i}" for i in range(8)], "start": s, "end": s + pd.Timedelta(days=14)})


def test_scored_window_and_events_are_the_registered_ones():
    assert b.SCORE_FROM == T("2025-06-28") and b.LAST < T(rule_v2.FROZEN_ON)
    ev = pd.read_csv(b.EVENTS, parse_dates=["start", "end"])
    assert len(ev) == 9 and set(ev.field) <= {*b.GABON.values(), *b.NIGERIA} and "Etame" not in set(ev.field)
    assert (ev.start >= b.SCORE_FROM).all() and (ev.end + pd.Timedelta(days=b.POST) <= b.LAST).all()


def test_verdicts():
    ev = _events()
    good = [(e.unit, e.start + pd.Timedelta(days=9), e.end) for e in ev.itertuples()]
    r = b.score(ev, _runs(good), SCORED)
    assert r["verdict"] == "PASS" and r["caught"] == r["matched"] == 8 and r["p"] < 0.001
    noise = [(u, x, x) for u in SCORED["Nigeria"] for x in ("2025-07-10", "2025-10-20", "2026-11-20")]
    assert b.score(ev, _runs(good + noise), SCORED)["verdict"] == "FAIL"          # right 8 times, wrong 24 times
    everyone = [(u, s, s) for u in CONTROLS for s in ev.start.unique()]
    assert b.score(ev, _runs(good + everyone), SCORED)["verdict"] == "FAIL"       # every flare dropped too: clouds
    assert b.score(ev.head(5), _runs(good), SCORED)["verdict"].startswith("INCONCLUSIVE")


def test_an_alarm_that_began_before_the_window_is_not_a_catch():
    ev = _events().head(1)
    r = b.score(ev, _runs([("S0", ev.start[0] - pd.Timedelta(days=4), ev.end[0])]), SCORED)
    assert r["caught"] == 0 and r["alarms"] == 1


def test_a_jump_at_the_version_change_leaves_that_period_out():
    ev = _events()
    ev.loc[0, ["start", "end"]] = T("2026-01-05"), T("2026-01-20")
    jump = [(u, "2025-12-28", "2026-01-10") for u in CONTROLS] + [("S0", "2026-01-15", "2026-01-25")]
    r = b.score(ev, _runs(jump), SCORED)
    assert r["seam_bad"] and not r["table"].observable[0] and r["observable"] == 7 and r["alarms"] == 0


def test_every_alarm_falls_on_a_testable_day():
    rng = np.random.default_rng(1)
    dates = pd.date_range("2025-02-01", periods=320)
    cl = pd.DataFrame([(d, "N20", u, rng.random() < (0.8 if u != "A" or d < T("2025-10-01") else 0.0))
                       for d in dates for u in "ABC"], columns=["date", "satellite", "unit", "detected"])
    a = nightly.alarms(cl)
    t = set(b.testable_days(cl).itertuples(index=False, name=None))
    assert len(a) and set(a[a.kind == "drop"][["unit", "date"]].itertuples(index=False, name=None)) <= t


def test_tail_is_the_binomial_when_chances_are_equal():
    assert b.tail([0.5] * 4, 3) == pytest.approx(5 / 16) and b.tail([0.2, 0.7], 0) == pytest.approx(1)


def test_check_and_reader_take_both_versions(tmp_path):
    v30 = "Lat_GMTCO,Lon_GMTCO,Date_Mscan,Temp_BB,RH,Cloud_Mask\n5.0,6.0,x,999999,1,0\n-1.0,9.0,x,1700,1,0\n"
    v40 = "Lat_GMTCO,Lon_GMTCO,Date_Mscan,Temp_primary,RH_primary,Cloud_Mask_Fixed,id_iremitter\n-1.0,9.0,x,1700,1,0,\n"
    with gzip.open(tmp_path / "VNF_j01_d20250815_noaa_v30-ez.csv.gz", "wt") as f:
        f.write(v30)
    (tmp_path / "VNF_j01_d20260101_eog_v40.easy.csv").write_text(v40)
    (tmp_path / "VNF_j02_d20260101_eog_v40.easy.csv").write_text(v40)              # NOAA-21: not in this test
    (tmp_path / "VNF_j01_d20261210_eog_v40.easy.csv").write_text(v40)              # live period: not counted
    (tmp_path / "absent_on_eog.txt").write_text("j01_20251206\n")
    missing, absent, narrow = b.check(tmp_path)
    assert len(missing) == len(b.planned()) - 3 and len(absent) == 1 and narrow == 1
    log = "file,rows_global,rows_kept,ingested_at,source\nVNF_j01_d20260101_eog_v40.easy.csv,9,1,{},x\n"
    (tmp_path / "ingest_log.csv").write_text(log.format("2026-12-04T10:00:00"))
    assert b.check(tmp_path)[2] == 1                                                # stored with the old Gabon box
    (tmp_path / "ingest_log.csv").write_text(log.format("2027-01-02T14:00:00"))
    assert b.check(tmp_path)[2] == 0                                                # wide box: that night had nothing there
    s = pd.DataFrame({"site_id": [7], "lat": [5.0], "lon": [6.001]})
    assert b.load_ng(s, tmp_path).pass_id.tolist() == ["2025-08-15_N20"]
    assert b.load_ng(s, tmp_path, min_temp_k=1400).empty


def test_an_empty_file_does_not_break_the_reader(tmp_path):
    head = "Lat_GMTCO,Lon_GMTCO,Date_Mscan,Temp_primary,RH_primary,Cloud_Mask_Fixed,id_iremitter\n"
    (tmp_path / "VNF_j01_d20260206_eog_v40.easy.csv").write_text(head)
    (tmp_path / "VNF_j01_d20260207_eog_v40.easy.csv").write_text(head + "5.0,6.0,x,1700,1,0,\n")
    s = pd.DataFrame({"site_id": [7], "lat": [5.0], "lon": [6.001]})
    for k in (None, 1400):
        assert b.load_ng(s, tmp_path, min_temp_k=k).pass_id.tolist() == ["2026-02-07_N20"]
