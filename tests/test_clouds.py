"""flarewatch.clouds on a small synthetic cloud mask file (the real ones are 56 MB)."""
import numpy as np
import pandas as pd
import pytest

from flarewatch import clouds

netCDF4 = pytest.importorskip("netCDF4")


def _fake(path, icm_value=3, csc_value=0.95):
    lat, lon = np.meshgrid(np.linspace(-4.2, -3.6, 120), np.linspace(10.6, 11.2, 120), indexing="ij")
    with netCDF4.Dataset(path, "w") as d:
        d.DayNightFlag = "Night"
        g, p = d.createGroup("geolocation_data"), d.createGroup("geophysical_data")
        for grp in (g, p):
            grp.createDimension("number_of_lines", 120)
            grp.createDimension("number_of_pixels", 120)
        g.createVariable("latitude", "f4", ("number_of_lines", "number_of_pixels"), fill_value=-999.9)[:] = lat
        g.createVariable("longitude", "f4", ("number_of_lines", "number_of_pixels"), fill_value=-999.9)[:] = lon
        icm = np.full(lat.shape, icm_value, "i1")
        icm[:60] = 0  # southern half cloudy (rows run from south to north)
        p.createVariable("Integer_Cloud_Mask", "i1", ("number_of_lines", "number_of_pixels"), fill_value=-1)[:] = icm
        p.createVariable("Clear_Sky_Confidence", "f4", ("number_of_lines", "number_of_pixels"),
                         fill_value=-999.9)[:] = np.where(icm == 0, 0.0, csc_value)


def test_granule_time_reads_both_name_styles():
    assert clouds.granule_time("CLDMSK_L2_VIIRS_NOAA20.A2026354.0106.002.2026354131439.nc") == \
        ("N20", pd.Timestamp("2026-12-20 01:06"))
    assert clouds.granule_time("CLDMSK_L2_VIIRS_NOAA20_A2026354_0106_002_2026354131439.nc")[1].day == 20


def test_summarise_measures_the_ring_around_each_site(tmp_path):
    f = tmp_path / "CLDMSK_L2_VIIRS_NOAA20.A2026354.0106.002.2026354131439.nc"
    _fake(f)
    s = pd.DataFrame({"site_id": [1, 2], "complex": ["A", "B"], "lat": [-3.75, -4.05], "lon": [10.9, 10.9]})
    r = clouds.summarise(f, s).set_index("site_id")
    assert r.loc[2, "ring_conf_clear"] == 0 and r.loc[1, "ring_conf_clear"] > 0.95   # south cloudy, north clear
    assert 0.9 < r.loc[1, "ring_csc"] <= 0.95
    assert (r.date == pd.Timestamp("2026-12-20")).all() and (r.ring_px > 100).all()


def test_find_granules_keeps_the_highest_version(monkeypatch):
    feed = {"feed": {"entry": [
        {"version_id": "1", "links": [{"href": "https://x/CLDMSK_L2_VIIRS_NOAA20.A2026354.0106.001.1.nc"}]},
        {"version_id": "2", "links": [{"href": "https://x/CLDMSK_L2_VIIRS_NOAA20.A2026354.0106.002.2.nc"},
                                      {"href": "https://x/browse.png"}]}]}}

    class R:
        headers = {}

        def raise_for_status(self):
            pass

        def json(self):
            return feed

    import requests
    monkeypatch.setattr(requests, "get", lambda *a, **k: R())
    g = clouds.find_granules("2026-12-20", "2026-12-20")
    assert [x["version"] for x in g] == ["2"]


def test_find_granules_reads_every_page(monkeypatch):
    def entry(hhmm):
        return {"links": [{"href": f"https://x/CLDMSK_L2_VIIRS_SNPP.A2025213.{hhmm}.002.1.nc"}]}

    class R:
        def __init__(self, entries, headers):
            self.entries, self.headers = entries, headers

        def raise_for_status(self):
            pass

        def json(self):
            return {"feed": {"entry": self.entries}}

    def get(url, params, headers, timeout):
        return R([entry("0106")], {}) if headers else R([entry("0100")], {"CMR-Search-After": "[1]"})

    import requests
    monkeypatch.setattr(requests, "get", get)
    assert len(clouds.find_granules("2025-08-01", "2025-08-01", "SNPP")) == 2
