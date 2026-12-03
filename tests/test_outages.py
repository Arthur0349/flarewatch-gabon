"""outages: alarms fire on a synthetic shutdown, score() counts it, no look-ahead."""
import numpy as np
import pandas as pd

from flarewatch import outages

MONTHS = pd.period_range("2015-01", "2018-12", freq="M")


def frame(rate, n=10, cols=("A", "B", "C", "D")):
    K = pd.DataFrame({c: np.full(len(MONTHS), round(rate * n)) for c in cols}, index=MONTHS, dtype=float)
    N = pd.DataFrame({c: np.full(len(MONTHS), n) for c in cols}, index=MONTHS, dtype=float)
    return K, N


def test_full_shutdown_is_a_drop_alarm_and_steady_fields_are_quiet():
    K, N = frame(0.9)
    K.loc["2017-06", "A"] = 0
    a = outages.alarms(K, N)
    assert set(a.unit) == {"A"}
    assert (a.month == pd.Period("2017-06", "M")).any() and (a.kind == "drop").all()


def test_new_flare_is_a_rise_alarm():
    K, N = frame(0.9)
    K.loc[:"2016-12", "B"] = 0
    a = outages.alarms(K, N)
    rise = a[(a.unit == "B") & (a.kind == "rise")]
    assert rise.month.min() == pd.Period("2017-01", "M")


def test_gabon_wide_dip_is_not_an_alarm():
    K, N = frame(0.9)
    K.loc["2017-10"] = 4  # every field dims the same month: atmosphere, not an outage
    assert outages.alarms(K, N).empty


def test_no_look_ahead():
    K, N = frame(0.9)
    K.loc["2017-06", "A"] = 0
    full = outages.alarms(K, N)
    cut = outages.alarms(K.loc[:"2017-06"], N.loc[:"2017-06"])
    assert full[full.month <= pd.Period("2017-06", "M")].drop(columns="field").reset_index(drop=True).equals(
        cut.drop(columns="field").reset_index(drop=True))


def test_score_counts_hits_and_episodes():
    a = pd.DataFrame({"unit": ["C01", "C01", "C01"], "month": pd.PeriodIndex(["2019-08", "2019-09", "2021-01"], freq="M"),
                      "kind": "drop", "field": "Etame"})
    truth = pd.DataFrame({"field": ["Etame", "Etame"], "kind": "outage",
                          "start": pd.to_datetime(["2019-08-05", "2014-03-15"]), "end": pd.to_datetime(["2019-08-14", "2014-03-21"])})
    r = outages.score(truth, a, fields=("Etame",))
    assert r == {"caught": 1, "events": 2, "true_episodes": 1, "episodes": 2}
