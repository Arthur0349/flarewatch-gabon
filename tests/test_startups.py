"""startups.new_clusters and step_changes on synthetic FIRMS-like detections."""
import pandas as pd
import pytest

from flarewatch import eog_monthly, startups

SITES = pd.DataFrame({"site_id": [1, 2, 3], "complex": ["C01", "C02", "C03"], "lat": [-1.0, -1.1, -0.9],
                      "lon": [10.0, 10.1, 9.9], "type": "upstream"})


@pytest.fixture(autouse=True)
def fake_sites(monkeypatch):
    monkeypatch.setattr(eog_monthly, "sites", lambda upstream_only=True: SITES.copy())


def dets(lat, lon, dates, site_id=-1, frp=2.0):
    dates = pd.to_datetime(dates)
    return pd.DataFrame({"latitude": lat, "longitude": lon, "date": dates, "acq_date": dates.strftime("%Y-%m-%d"),
                         "frp": frp, "site_id": site_id, "pass_id": dates.strftime("%Y-%m-%d") + "_N"})


def test_new_cluster_found_only_if_it_starts_in_window():
    old = dets(-2.0, 11.0, pd.date_range("2025-01-01", "2026-06-30", freq="5D"))   # burning all along
    new = dets(-2.5, 11.5, pd.date_range("2026-04-20", "2026-08-30", freq="4D"))   # starts in April 2026
    one_off = dets(-3.0, 12.0, ["2026-04-25"] * 3)                                  # single night: fire
    d = pd.concat([old, new, one_off], ignore_index=True)
    out = startups.new_clusters(d, "2026-03-01", "2026-08-01")
    assert len(out) == 1
    assert abs(out.lat.iloc[0] + 2.5) < 0.01 and out["first"].iloc[0] == pd.Timestamp("2026-04-20")
    assert out.near_complex.iloc[0] in {"C01", "C02", "C03"} and out.near_km.iloc[0] > 100


def test_step_change_ranks_the_site_that_lights_up():
    days = pd.date_range("2025-09-01", "2026-12-31", freq="3D")
    ref = pd.concat([dets(-1.1, 10.1, days, site_id=2), dets(-0.9, 9.9, days, site_id=3)])  # always on: clear proxy
    target = dets(-1.0, 10.0, days[days >= "2026-05-01"], site_id=1, frp=5.0)              # lights up after April
    out = startups.step_changes(pd.concat([ref, target], ignore_index=True), "2026-04-16")
    assert out.site_id.iloc[0] == 1
    assert out.det_before.iloc[0] == 0 and out.det_after.iloc[0] == 1
