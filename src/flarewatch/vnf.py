"""VIIRS Nightfire (VNF) nightly files, read locally and matched to the catalog sites.

LICENCE: VNF data are licensed by the Earth Observation Group (Colorado School of Mines) and must not be
redistributed in machine-readable form, nor as public time series finer than weekly (licence 1b, 1f).
Keep the files in data/raw/vnf/ (ignored by git) and commit only code and aggregate results.
tests/test_vnf.py fails if VNF data end up anywhere else in the repository.

Two formats, recognised from the file name:
  v30  VNF_j01_d20250815_noaa_v30-ez.csv.gz   2018 to Dec 2025, columns Temp_BB, RH, Cloud_Mask
  v40  VNF_j01_d20261201_eog_v40.easy.csv     Dec 2025 onwards, columns Temp_primary, RH_primary,
                                              Cloud_Mask_Fixed, plus EOG's own emitter id (id_iremitter)
Satellites: npp = S-NPP, j01 = NOAA-20, j02 = NOAA-21 (same codes as FIRMS: SNPP, N20, N21).
Fill value 999999 (no temperature fit) becomes NaN: such detections are kept but flagged.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from . import area, eog_monthly, fields
from .config import DATA, load_settings

NAME = re.compile(r"VNF_(?P<sat>npp|j01|j02)_d(?P<day>\d{8})_(?:noaa|eog)_v(?P<ver>\d+)[-._](?:ez|easy)\.csv(?:\.gz)?$")
SAT = {"npp": "SNPP", "j01": "N20", "j02": "N21"}
COLUMNS = {  # our name: (v30 column, v40 column)
    "lat": ("Lat_GMTCO", "Lat_GMTCO"),
    "lon": ("Lon_GMTCO", "Lon_GMTCO"),
    "time": ("Date_Mscan", "Date_Mscan"),
    "temp_k": ("Temp_BB", "Temp_primary"),
    "rh": ("RH", "RH_primary"),
    "cloud": ("Cloud_Mask", "Cloud_Mask_Fixed"),
    "emitter_id": (None, "id_iremitter"),
}
FILL = 999999


def _cfg() -> dict:
    return load_settings()["vnf"]


def parse_name(path) -> dict:
    """Satellite, night and version from a VNF file name; ValueError for anything else."""
    m = NAME.search(Path(path).name)
    if not m:
        raise ValueError(f"Not a VNF easy file: {Path(path).name}")
    return {"satellite": SAT[m["sat"]], "night": pd.Timestamp(m["day"]), "version": int(m["ver"])}


def read_file(path) -> pd.DataFrame:
    """One nightly file, inside the region box, in our column names."""
    meta = parse_name(path)
    k = 1 if meta["version"] >= 40 else 0
    use = {ours: cols[k] for ours, cols in COLUMNS.items() if cols[k]}
    d = pd.read_csv(path, usecols=list(use.values()), low_memory=False).rename(columns={v: o for o, v in use.items()})
    for c in ("lat", "lon", "temp_k", "rh", "cloud", "emitter_id"):
        if c in d:
            d[c] = pd.to_numeric(d[c], errors="coerce").replace(FILL, np.nan)
    if "emitter_id" not in d:
        d["emitter_id"] = np.nan
    box = load_settings()["region"]
    d = d[d.lon.between(box["lon_min"], box["lon_max"]) & d.lat.between(box["lat_min"], box["lat_max"])].copy()
    d["time"] = pd.to_datetime(d.time.astype(str).str.replace("/", "-"), errors="coerce", utc=True).dt.tz_localize(None)
    return d.assign(**meta)


def load(raw_dir=None) -> pd.DataFrame:
    """Every VNF easy file in data/raw/vnf/ (or raw_dir), one row per detection in the region."""
    raw_dir = Path(raw_dir) if raw_dir else DATA / "raw" / "vnf"
    files = sorted(p for p in raw_dir.glob("VNF_*") if NAME.search(p.name))
    if not files:
        raise FileNotFoundError(f"No VNF easy files in {raw_dir}")
    d = pd.concat([read_file(f) for f in files], ignore_index=True)
    return d.drop_duplicates(["satellite", "night", "lat", "lon", "time"]).reset_index(drop=True)


def all_sites() -> pd.DataFrame:
    """EOG catalog sites plus extra_sites.csv (flare sites as category 'oil', flameless platforms as 'platform').

    Complexes marked 'exclude' in site_checks.csv (the SOGARA refinery) become category 'excluded', so their
    detections are still matched (and not mistaken for unknown flares) but never count as field signals.
    """
    s = eog_monthly.sites(upstream_only=False)[["site_id", "lat", "lon", "complex", "category"]]
    x = fields.extra_sites()
    x = x.assign(category=x.flare_seen.map({"yes": "oil"}).fillna("platform"))[s.columns]
    out = pd.concat([s, x], ignore_index=True)
    out.loc[out.complex.isin(fields.excluded_complexes()), "category"] = "excluded"
    return out


def match(d: pd.DataFrame) -> pd.DataFrame:
    """Attach the nearest site within vnf.match_km (EOG catalog or extra_sites.csv), its complex and category.

    in_gabon: on Gabon's land or in its waters (flarewatch.area); the region box also holds flares of
    Equatorial Guinea and Congo, which no field signal should use.
    is_flare: temperature at or above vnf.min_temp_k. Detections without a temperature fit are not flares
    by this test but are kept (fitted=False): on known flare sites they are usually faint flares.
    """
    c = _cfg()
    s = all_sites()
    bt = BallTree(np.radians(s[["lat", "lon"]]), metric="haversine")
    dist, idx = bt.query(np.radians(d[["lat", "lon"]]), k=1)
    m = d.assign(dist_km=dist[:, 0] * 6371.0)
    m["site_id"] = np.where(m.dist_km <= c["match_km"], s.site_id.values[idx[:, 0]], -1)
    m = m.merge(s[["site_id", "complex", "category"]], on="site_id", how="left")
    m["in_gabon"] = area.in_gabon(m.lat, m.lon) if len(m) else pd.Series(dtype=bool)
    m["fitted"] = m.temp_k.notna()
    m["is_flare"] = m.temp_k >= c["min_temp_k"]
    return m


def site_nights(m: pd.DataFrame) -> pd.DataFrame:
    """One row per (complex, night, satellite) with at least one detection on an oil site of that complex."""
    oil = m[(m.category == "oil") & m.in_gabon]
    return oil.groupby(["complex", "night", "satellite"]).agg(
        detections=("lat", "size"), max_temp_k=("temp_k", "max")).reset_index()
