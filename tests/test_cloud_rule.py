"""analysis/cloud_rule.py on synthetic data only: a stop under clear sky alarms, the same gap under cloud does not."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location("cloud_rule", Path(__file__).parents[1] / "analysis" / "cloud_rule.py")
cr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cr)


def _looks(csc_in_gap):
    days = pd.date_range("2024-01-01", periods=240)
    gap = (days >= "2024-07-01") & (days < "2024-07-29")
    rng = np.random.default_rng(0)
    return pd.DataFrame({"date": days, "satellite": "N20", "unit": "C01",
                         "w": cr.weight(np.where(gap, csc_in_gap, 0.95)), "seen": (rng.random(240) < 0.7) & ~gap})


def test_weight_bins_match_the_document():
    assert cr.weight([0, 0.1, 0.11, 0.5, 0.95, 1]).tolist() == [0.09, 0.09, 0.33, 0.65, 1.0, 1.0]


def test_count_dist_is_binomial_when_chances_are_equal():
    from scipy.stats import binom
    assert np.allclose(cr.count_dist([0.3] * 9), binom.pmf(range(10), 9, 0.3))


@pytest.mark.parametrize("csc, expected", [(0.95, True), (0.02, False)])
def test_gap_alarms_only_under_clear_sky(csc, expected):
    a = cr.alarms(_looks(csc))
    assert ((a.kind == "drop") & (a.date < "2024-07-29")).any() == expected


def test_overpass_merges_neighbouring_files_and_matches_by_time():
    t = pd.to_datetime(["2024-03-01 00:06", "2024-03-01 00:12", "2024-03-01 23:50"])
    cloud = pd.DataFrame({"site_id": 1, "satellite": "N20", "granule_start": t, "ring_px": [10, 30, 40], "ring_csc": [0, 1.0, 1.0]})
    det = pd.DataFrame({"site_id": [1], "satellite": ["N20"], "acq_date": ["2024-03-01"], "acq_time": ["0010"]})
    o = cr.overpasses(cloud, det, pd.DataFrame({"site_id": [1], "complex": ["C01"]}))
    assert o.seen.tolist() == [True, False] and o.w.tolist() == [0.79, 1.0]
