"""NASA FIRMS VIIRS detections (2024-06 onwards), matched to EOG catalog sites.

Put the unzipped FIRMS CSVs (fire_archive_*.csv and fire_nrt_*.csv) in data/raw/firms/.
They stay out of git (data/raw is ignored).

Cloud handling: FIRMS has no clear-sky flag. A satellite pass counts as 'clear' for a site
if at least one frequently-detected oil flare within `ref_km` was seen on that pass.
"""
import glob
import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree
from .config import DATA
from . import eog_monthly

R_KM = 6371.0


def load_night(raw_dir=DATA / "raw" / "firms") -> pd.DataFrame:
    files = glob.glob(str(raw_dir / "*.csv"))
    if not files:
        raise FileNotFoundError(f"No FIRMS CSVs in {raw_dir}")
    d = pd.concat([pd.read_csv(f, dtype={"version": str, "acq_time": str}) for f in files], ignore_index=True)
    d = d[d.daynight == "N"].copy()
    d["date"] = pd.to_datetime(d.acq_date)
    d["pass_id"] = d.acq_date + "_" + d.satellite
    return d.drop_duplicates(["latitude", "longitude", "acq_date", "acq_time", "satellite"])


def match_sites(d: pd.DataFrame, max_km: float = 1.0) -> pd.DataFrame:
    s = eog_monthly.sites(upstream_only=False)
    bt = BallTree(np.radians(s[["lat", "lon"]]), metric="haversine")
    dist, idx = bt.query(np.radians(d[["latitude", "longitude"]]), k=1)
    d = d.assign(dist_km=dist[:, 0] * R_KM)
    d["site_id"] = np.where(d.dist_km <= max_km, s.site_id.values[idx[:, 0]], -1)
    return d


def _hav(la1, lo1, la2, lo2):
    la1, lo1, la2, lo2 = map(np.radians, [la1, lo1, la2, lo2])
    a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * R_KM * np.arcsin(np.sqrt(a))


def clear_pass_signal(d: pd.DataFrame, site_ids: list[int], ref_km: float = 150) -> pd.DataFrame:
    """One row per clear pass: was the target detected, and its summed FRP (MW, 0 if not)."""
    s = eog_monthly.sites().set_index("site_id")
    la, lo = s.loc[site_ids, "lat"].mean(), s.loc[site_ids, "lon"].mean()
    near = s[(_hav(la, lo, s.lat, s.lon) < ref_km) & (~s.index.isin(site_ids))].index
    freq = d[d.site_id.isin(near)].groupby("site_id").pass_id.nunique()
    ref = freq[freq >= 0.4 * freq.max()].index
    clear = d[d.site_id.isin(ref)][["pass_id", "date"]].drop_duplicates()
    det = d[d.site_id.isin(site_ids)].groupby("pass_id").frp.sum()
    clear["detected"] = clear.pass_id.isin(det.index)
    clear["frp"] = clear.pass_id.map(det).fillna(0.0)
    clear.attrs["n_reference_flares"] = len(ref)
    return clear
