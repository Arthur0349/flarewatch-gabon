"""VIIRS Nightfire reader (src/flarewatch/vnf.py) on synthetic files, and the licence guard."""
import gzip
import subprocess

import numpy as np
import pandas as pd
import pytest

from flarewatch import vnf
from flarewatch.config import ROOT

V30 = ("id,id_Key,Date_Proc,Lat_GMTCO,Lon_GMTCO,Date_Mscan,Date_LTZ,Temp_BB,Temp_Bkg,ESF_BB,RHI,RH,Methane_EQ,CO2_EQ,"
       "Area_Pixel,Area_BB,Cloud_Mask,QF_Fit,QF_Detect,Sample_M10,Line_M10,Sample_DNB,Line_DNB,File_M10,File_DNB,Source_ID\n"
       "1,k1,p,-3.8574,10.9462,2025/08/15 01:26:54.337,t,1639,285,1,1,5.06,999999,999999,1,1,3,34,1,1,1,1,1,f,f,\n"
       "2,k2,p,-1.2381,8.7381,2025/08/15 01:26:16.819,t,999999,285,1,1,999999,999999,999999,1,1,0,0,1,1,1,1,1,f,f,\n"
       "3,k3,p,42.72,24.16,2025/08/15 23:14:00.178,t,902,285,1,1,2.05,999999,999999,1,1,0,34,1,1,1,1,1,f,f,\n")
V40 = ("id,id_Key,Lat_GMTCO,Lon_GMTCO,Height_GMTCO,Date_Mscan,Date_LTZ,Cloud_Mask_Fixed,Temp_primary,Area_primary,"
       "RH_primary,Temp_secondary,Area_secondary,RH_secondary,Temp_background,Area_background,Temp_primary_dual,"
       "Area_primary_dual,RH_primary_dual,Temp_background_dual,Area_background_dual,Dtct_Type,Alg_Path,M14_dtct,"
       "id_iremitter,Lat_iremitter,Lon_iremitter,Type_iremitter,Category_iremitter,NCEI_ISO,Sample_M10,Line_M10,File_M10,Flow_rate\n"
       "5,k5,-0.390054,9.341422,0,2026-12-01 00:24:58.186985+00:00,t,3,1793.86,0.1,4.71,999999.0,999999.0,999999.0,"
       "999999.0,999999.0,999999.0,999999.0,999999.0,999999.0,999999.0,4,1,0,1279.0,,,upstream,,,1,1,f,\n"
       "6,k6,-0.7756,11.9162,0,2026-12-01 00:25:00.000000+00:00,t,0,1050.0,0.1,3.0,999999.0,999999.0,999999.0,"
       "999999.0,999999.0,999999.0,999999.0,999999.0,999999.0,999999.0,1,1,0,,,,,,,1,1,f,\n")


@pytest.fixture
def raw(tmp_path):
    with gzip.open(tmp_path / "VNF_j01_d20250815_noaa_v30-ez.csv.gz", "wt") as f:
        f.write(V30)
    (tmp_path / "VNF_npp_d20261201_eog_v40.easy.csv").write_text(V40)
    (tmp_path / "VNF_j01_d20261201_eog_v40.kmz").write_text("ignored")
    return tmp_path


def test_file_names_give_satellite_night_and_version():
    assert vnf.parse_name("VNF_j02_d20260101_eog_v40.easy.csv") == {
        "satellite": "N21", "night": pd.Timestamp("2026-01-01"), "version": 40}
    assert vnf.parse_name("VNF_npp_d20250815_noaa_v30-ez.csv.gz")["satellite"] == "SNPP"
    with pytest.raises(ValueError):
        vnf.parse_name("VNF_j01_d20250815_noaa_v30.csv.gz")  # full file, not the easy one


def test_both_formats_load_into_the_same_columns(raw):
    d = vnf.load(raw)
    assert len(d) == 4  # the Bulgarian detection is outside the region box, the .kmz is skipped
    assert set(d.satellite) == {"N20", "SNPP"} and set(d.version) == {30, 40}
    assert d.time.notna().all() and d.time.dt.tz is None
    no_fit = d[(d.version == 30) & (d.lat < -1)].sort_values("lat").iloc[-1]
    assert np.isnan(no_fit.temp_k) and np.isnan(no_fit.rh)  # 999999 fill values become NaN
    assert d[d.version == 40].emitter_id.dropna().tolist() == [1279.0]


def test_match_flags_flares_by_temperature_and_attaches_sites(raw):
    m = vnf.match(vnf.load(raw))
    etame = m[m.lat.round(2) == -3.86].iloc[0]
    assert etame.site_id == 1367 and etame.complex == "C01" and etame.is_flare
    cool = m[m.lon.round(2) == 11.92].iloc[0]
    assert not cool.is_flare and cool.fitted
    assert not m[~m.fitted].is_flare.any()
    assert set(vnf.site_nights(m).complex) >= {"C01", "C16"}


def test_extra_sites_are_matched_too(tmp_path):
    row = V40.splitlines()[1].replace("-0.390054,9.341422", "-1.8457,10.0074")
    (tmp_path / "VNF_j01_d20261201_eog_v40.easy.csv").write_text(V40.splitlines()[0] + "\n" + row + "\n")
    m = vnf.match(vnf.load(tmp_path))
    assert m.site_id.tolist() == [90001] and m.complex.tolist() == ["X01"] and m.category.tolist() == ["oil"]


def test_no_vnf_data_is_tracked_in_the_repository():
    """Licence 1b: VNF data must not be redistributed in machine-readable form."""
    try:
        tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    except (FileNotFoundError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    assert not [f for f in tracked if f.split("/")[-1].startswith("VNF_")]
    markers = ("Lat_GMTCO", "Temp_primary", "id_iremitter", "Date_Mscan")
    for f in tracked:
        if f.endswith((".csv", ".csv.gz")):
            opener = gzip.open if f.endswith(".gz") else open
            with opener(ROOT / f, "rt", errors="ignore") as fh:
                header = fh.readline()
            assert not any(k in header for k in markers), f"{f} looks like VNF data"
