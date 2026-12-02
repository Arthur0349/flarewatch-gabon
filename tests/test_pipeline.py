"""Synthetic test: two fake flares (one goes dark) plus random bush fires."""
import numpy as np
import pandas as pd

from flarewatch import aggregate, cluster, model


def fake_detections(seed=0):
    rng = np.random.default_rng(seed)
    days = pd.date_range("2026-01-01", "2026-06-30", freq="D")
    rows = []
    for d in days:
        rows.append(dict(date=d, lat=-1.0 + rng.normal(0, .002), lon=9.0 + rng.normal(0, .002), temp_k=1800, radiant_heat_mw=10 + rng.normal(0, .5)))
        if d < pd.Timestamp("2026-06-15"):  # site B dies mid-June
            rows.append(dict(date=d, lat=-2.0 + rng.normal(0, .002), lon=10.0 + rng.normal(0, .002), temp_k=1750, radiant_heat_mw=4 + rng.normal(0, .3)))
    for _ in range(40):  # scattered cooler fires, filtered out by temperature
        rows.append(dict(date=rng.choice(days), lat=rng.uniform(-3, 1), lon=rng.uniform(9, 13), temp_k=900, radiant_heat_mw=2))
    return pd.DataFrame(rows)


def test_end_to_end():
    det = fake_detections()
    det = det[det.temp_k >= 1400]
    det, sites = cluster.assign_sites(det)
    assert len(sites) == 2
    night = aggregate.nightly(det)
    dark = aggregate.dark_sites(night)
    assert len(dark) == 1

    month = aggregate.monthly(night)
    site_a = sites.loc[sites.lon.sub(9).abs().idxmin(), "site_id"]
    fh = model.field_heat(month, [{"name": "A", "flare_site_ids": [int(site_a)]}])
    truth = pd.DataFrame({"field": ["A"] * 2, "period_start": ["2026-01-01", "2026-04-01"],
                          "period_end": ["2026-03-31", "2026-06-30"], "value": [20000, 20000]})
    scored = model.fit_and_score(fh, truth, train_until="2026-04-30")
    assert abs(scored.error_pct.iloc[0]) < 10
