"""Cloud proxy of firms.clear_pass_signal on a synthetic scene.

Target site 1 plus reference flares 2 and 3 nearby; site 9 is far away (outside ref_km).
Pass P3 is 'cloudy': no reference flare seen, so it must be dropped even though the target is silent.
"""
import numpy as np
import pandas as pd
import pytest

from flarewatch import eog_monthly, firms

SITES = pd.DataFrame({"site_id": [1, 2, 3, 9], "lat": [-1.0, -1.1, -0.9, 3.0], "lon": [10.0, 10.1, 9.9, 15.0],
                      "type": "upstream"})


@pytest.fixture(autouse=True)
def fake_sites(monkeypatch):
    monkeypatch.setattr(eog_monthly, "sites", lambda upstream_only=True: SITES.copy())


def det(rows):
    d = pd.DataFrame(rows, columns=["pass_id", "site_id", "frp"])
    d["date"] = pd.to_datetime(d.pass_id.str[1:].astype(int), unit="D", origin="2025-01-01")
    return d


def test_cloudy_pass_dropped_and_silent_target_scored_zero():
    d = det([("P1", 1, 5.0), ("P1", 2, 3.0), ("P1", 3, 3.0),  # clear, target seen
             ("P2", 2, 3.0), ("P2", 3, 3.0),                    # clear, target silent -> 0
             ("P3", 9, 8.0)])                                    # cloudy locally: only a far site seen
    c = firms.clear_pass_signal(d, [1]).set_index("pass_id")
    assert list(c.index) == ["P1", "P2"]
    assert c.loc["P1", "frp"] == 5.0 and c.loc["P1", "detected"]
    assert c.loc["P2", "frp"] == 0.0 and not c.loc["P2", "detected"]
    assert c.attrs["n_reference_flares"] == 2


def test_rarely_seen_flare_is_not_a_reference():
    # Site 3 seen on 1 pass of 10 (< 40% of site 2): not a reference, so P_only3 is not clear
    rows = [(f"P{i}", 2, 3.0) for i in range(10)] + [("P99", 3, 3.0)]
    with pytest.warns(UserWarning, match="1 reference flare"):
        c = firms.clear_pass_signal(det(rows), [1])
    assert "P99" not in set(c.pass_id)
    assert c.attrs["n_reference_flares"] == 1


def test_target_sites_never_used_as_their_own_reference():
    d = det([("P1", 1, 5.0), ("P1", 2, 3.0), ("P2", 1, 5.0)])  # P2: only the target is seen
    with pytest.warns(UserWarning):
        c = firms.clear_pass_signal(d, [1])
    assert list(c.pass_id) == ["P1"]


def test_monthly_signal_needs_min_passes():
    c = pd.DataFrame({"date": pd.to_datetime(["2025-01-03", "2025-01-10", "2025-01-20", "2025-02-01"]),
                      "frp": [3.0, 0.0, 6.0, 9.0], "detected": [True, False, True, True]})
    m = firms.monthly_signal(c, min_passes=3)
    assert len(m) == 1
    assert m.heat.iloc[0] == pytest.approx(3.0) and m.det_rate.iloc[0] == pytest.approx(2 / 3)


def test_match_sites_within_distance():
    d = pd.DataFrame({"latitude": [-1.0, -1.0], "longitude": [10.005, 10.5]})  # ~0.6 km and ~55 km from site 1
    out = firms.match_sites(d, max_km=1.0)
    assert list(out.site_id) == [1, -1]
    assert np.isclose(out.dist_km.iloc[0], 0.56, atol=0.05)
