"""nightly.alarms / episodes / score on a synthetic clear-pass series."""
import numpy as np
import pandas as pd

from flarewatch import nightly


def series(off=None, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.date_range("2020-01-01", "2020-12-31")
    det = rng.random(len(days)) < 0.8
    if off:
        det[(days >= off[0]) & (days <= off[1])] = False
    return pd.DataFrame({"date": days, "unit": "C01", "detected": det})


def test_month_long_shutdown_raises_one_drop_episode_and_score_catches_it():
    e = nightly.episodes(nightly.alarms(series(off=("2020-07-01", "2020-07-31"))))
    assert len(e) == 1 and e.kind.iloc[0] == "drop" and e.field.iloc[0] == "Etame"
    assert pd.Timestamp("2020-07-05") <= e.start.iloc[0] <= pd.Timestamp("2020-07-31")
    truth = pd.DataFrame({"field": ["Etame"], "kind": ["outage"], "start": [pd.Timestamp("2020-07-01")],
                          "end": [pd.Timestamp("2020-07-31")]})
    h, n, good, ne, _ = nightly.score(truth, e, fields=("Etame",))
    assert (h, n, good, ne) == (1, 1, 1, 1)


def test_steady_flare_has_no_alarm():
    assert nightly.alarms(series()).empty
