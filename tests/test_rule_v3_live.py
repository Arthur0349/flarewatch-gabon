"""rule-v3 live on synthetic nights: what is logged, and what is not."""
import importlib.util
import sys

import numpy as np
import pandas as pd

from flarewatch import rule_v2
from flarewatch.config import ROOT

sys.path.insert(0, str(ROOT / "analysis"))
spec = importlib.util.spec_from_file_location("rule_v3_live", ROOT / "analysis" / "rule_v3_live.py")
live = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)


def test_only_alarms_raised_from_the_start_date_are_logged_and_only_as_hashes(monkeypatch, tmp_path):
    r = np.random.default_rng(2)
    days = pd.date_range(live.HISTORY_FROM, "2027-03-10")
    s = {"Nigeria": pd.DataFrame({"site_id": range(20), "lat": 4 + r.random(20), "lon": 5 + r.random(20),
                                  "unit": [f"N{i}" for i in range(20)], "field": ["Agbami", "Erha", *[""] * 18], "role": ""})}
    see = r.random((len(days), 20)) < .85
    see[days >= "2027-01-25", 0] = False                                   # Agbami stops during the trial
    see[(days >= "2026-12-01") & (days < "2027-02-01"), 1] = False          # Erha stopped before it
    i, j = np.nonzero(see)
    det = pd.DataFrame({"site_id": j, "temp_k": 1800.0, "date": days[i]})
    det["pass_id"] = det.date.dt.strftime("%Y-%m-%d") + "_N20"
    ps = pd.DataFrame({"date": days, "satellite": "N20", "pass_id": days.strftime("%Y-%m-%d") + "_N20"})
    monkeypatch.setattr(live.t, "load", lambda sites, raw=None: ({"Nigeria": det}, ps))
    eps, _, names = live.run(s=s)
    assert list(eps.unit) == ["N0"] and eps.start[0] >= pd.Timestamp("2027-02-01")
    assert live.is_scored("Nigeria", names[("Nigeria", "N0")]) and not live.is_scored("Angola", "Dalia")
    log, pub = tmp_path / "log.csv", tmp_path / "pub.csv"
    assert rule_v2.log_new(eps, "2027-03-12", log, pub, rule="rule-v3") == 1
    assert rule_v2.log_new(eps, "2027-03-19", log, pub, rule="rule-v3") == 0
    assert "N0" not in pub.read_text() and "2027-02" not in pub.read_text() and "rule-v3" in pub.read_text()


def test_the_trial_starts_after_the_registration_with_enough_history():
    assert live.LIVE_FROM == pd.Timestamp("2027-01-03") and (live.LIVE_FROM - live.HISTORY_FROM).days >= 208
