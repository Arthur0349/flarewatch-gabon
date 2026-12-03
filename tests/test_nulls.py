"""Null models used to score the alarm (src/flarewatch/nulls.py)."""
import numpy as np
import pandas as pd

from flarewatch import nulls

ACTIVE = {"Etame": ("2013-01-01", "2026-11-30")}
TRUTH = pd.DataFrame({"field": ["Etame"], "kind": ["outage"], "start": [pd.Timestamp("2019-08-10")],
                      "end": [pd.Timestamp("2019-08-20")]})


def test_season_redate_keeps_duration_and_time_of_year_but_changes_year():
    rng = np.random.default_rng(0)
    for _ in range(200):
        t = nulls.redate(TRUTH, ACTIVE, "season", rng, jitter=15).iloc[0]
        assert t.end - t.start == pd.Timedelta(days=10)
        assert t.start.year != 2019 and 2013 <= t.start.year <= 2026
        assert abs(t.start.dayofyear - TRUTH.start.iloc[0].dayofyear) <= 16  # +1 for leap years


def test_clear_redate_picks_dates_with_a_similar_number_of_clear_passes():
    days = pd.date_range("2013-01-01", "2026-12-31")
    many = (days.month == 8)  # 2 clear passes a day in August, none otherwise
    cl = pd.DataFrame({"date": np.repeat(days[many], 2), "unit": "C01", "detected": True})
    pools = nulls.clear_pools(TRUTH, ACTIVE, cl)
    rng = np.random.default_rng(0)
    for _ in range(100):
        t = nulls.redate(TRUTH, ACTIVE, "clear", rng, pools).iloc[0]
        assert t.start.month in (7, 8)  # windows overlapping a clear August


def test_matched_permutation_scores_an_alarm_only_when_it_overlaps():
    eps = pd.DataFrame({"unit": ["C01"], "kind": ["drop"], "start": [pd.Timestamp("2019-08-12")],
                        "end": [pd.Timestamp("2019-08-15")], "field": ["Etame"]})
    r = nulls.matched_permutation(TRUTH, eps, ACTIVE, how="season", n=50, fields=("Etame",))
    assert len(r) == 50 and r.caught.max() == 0  # never the real year, so never the real alarm
