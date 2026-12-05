"""rule-v2: rule-v1's alarm on Nightfire. Synthetic data only (VNF files are licensed and never committed)."""
import csv

import numpy as np
import pandas as pd

from flarewatch import nightly
from flarewatch import rule_v2 as r


def _toy(stop_day=170, days=200, seed=0):
    """Three nearby units seen on 90% of nightly passes; unit A stops flaring on stop_day."""
    rng = np.random.default_rng(seed)
    s = pd.DataFrame({"site_id": [1, 2, 3], "lat": [-3.9, -3.8, -3.7], "lon": [10.9, 10.8, 10.7],
                      "complex": ["A", "B", "C"], "category": "oil", "unit": ["A", "B", "C"]})
    dates = pd.date_range("2026-06-01", periods=days)
    passes = pd.DataFrame({"date": dates, "satellite": "N20"})
    passes["pass_id"] = passes.date.dt.strftime("%Y-%m-%d") + "_N20"
    rows = []
    for i, p in passes.iterrows():
        for sid, u in ((1, "A"), (2, "B"), (3, "C")):
            if rng.random() < 0.9 and not (u == "A" and i >= stop_day):
                rows.append((sid, p.pass_id, p.date))
    det = pd.DataFrame(rows, columns=["site_id", "pass_id", "date"])
    return det, passes, s


def test_parameters_are_rule_v1_defaults():
    import inspect
    a = inspect.signature(nightly.alarms).parameters
    for k in ("win", "base_days", "alpha", "p_on", "p_off", "nmin"):
        assert r.PARAMS[k] == a[k].default, k
    assert r.PARAMS["maxgap"] == inspect.signature(nightly.episodes).parameters["maxgap"].default
    f = inspect.signature(nightly.field_passes).parameters
    for k in ("ref_km", "act_days", "vis_min"):
        assert r.PARAMS[k] == f[k].default, k


def test_a_stopped_flare_raises_a_drop_and_the_others_stay_quiet():
    det, passes, s = _toy()
    _, a, eps = r.run(det, passes, s)
    stop = passes.date[170]
    drops = eps[(eps.unit == "A") & (eps.kind == "drop")]
    assert len(drops) == 1 and stop <= drops.start.iloc[0] <= stop + pd.Timedelta(days=14)
    assert eps[eps.unit != "A"].empty


def test_episodes_are_logged_once_and_only_as_hashes_in_the_public_file(tmp_path):
    eps = pd.DataFrame({"unit": ["C28", "C01"], "kind": ["drop", "rise"],
                        "start": pd.to_datetime(["2026-12-20", "2026-11-01"]),
                        "end": pd.to_datetime(["2026-12-25", "2026-11-02"])})
    local, pub = tmp_path / "local.csv", tmp_path / "commits.csv"
    assert r.log_new(eps, "2026-12-26", local, pub) == 1        # the November episode predates the freeze
    assert r.log_new(eps, "2026-12-27", local, pub) == 0        # already logged
    row = next(csv.DictReader(open(local)))
    assert row["unit"] == "C28" and row["first_alarm"] == "2026-12-20"
    assert r.digest(row["salt"], row["unit"], row["kind"], row["first_alarm"]) == row["sha256"]
    text = pub.read_text()
    assert row["sha256"] in text and "C28" not in text and "2026-12-20" not in text and row["salt"] not in text


def test_the_local_log_is_ignored_by_git():
    import subprocess

    from flarewatch.config import ROOT
    out = subprocess.run(["git", "check-ignore", "-q", str(r.LOCAL_LOG)], cwd=ROOT)
    assert out.returncode == 0


def test_variant_is_logged_under_its_own_rule_name(tmp_path):
    eps = pd.DataFrame({"unit": ["C28"], "kind": ["drop"], "start": pd.to_datetime(["2026-12-20"]),
                        "end": pd.to_datetime(["2026-12-25"])})
    local, pub = tmp_path / "local.csv", tmp_path / "commits.csv"
    assert r.log_new(eps, "2026-12-26", local, pub) == 1
    assert r.log_new(eps, "2026-12-26", local, pub, rule="rule-v2-1400k") == 1   # same episode, other rule
    rows = list(csv.DictReader(open(local)))
    assert {x["rule"] for x in rows} == {"rule-v2", "rule-v2-1400k"}
    v = rows[1]
    assert r.digest(v["salt"], v["unit"], v["kind"], v["first_alarm"], v["rule"]) == v["sha256"]


def test_coverage_counts_nights_per_month_and_satellite():
    p = pd.DataFrame({"date": pd.to_datetime(["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-02"]),
                      "satellite": ["N20", "N20", "N20", "N21"]})
    c = r.coverage(p).set_index(["month", "satellite"])
    assert c.loc[("2026-12", "N20"), "nights"] == 2 and c.loc[("2026-11", "N20"), "days_in_month"] == 30
    assert set(c.columns) == {"nights", "days_in_month"}
