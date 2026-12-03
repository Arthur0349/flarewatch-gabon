"""NASA FIRMS VIIRS detections (2024-06 onwards), matched to EOG catalog sites.

Put the unzipped FIRMS CSVs (fire_archive_*.csv and fire_nrt_*.csv) in data/raw/firms/.
They stay out of git (data/raw is ignored).

Cloud handling: FIRMS has no clear-sky flag. A satellite pass counts as 'clear' for a site
if at least one frequently-detected oil flare within `ref_km` was seen on that pass.
Known weakness: if the reference flares go dark for their own reasons (shut-in, same operator),
passes are wrongly treated as cloudy. Fewer reference flares = more fragile; a warning is raised.
Thresholds live in config/settings.yaml (section `firms`).
"""
import glob
import warnings

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from . import eog_monthly
from .config import DATA, load_settings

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


def _cfg() -> dict:
    return load_settings()["firms"]


def match_sites(d: pd.DataFrame, max_km: float | None = None) -> pd.DataFrame:
    max_km = _cfg()["match_km"] if max_km is None else max_km
    s = eog_monthly.sites(upstream_only=False)
    bt = BallTree(np.radians(s[["lat", "lon"]]), metric="haversine")
    dist, idx = bt.query(np.radians(d[["latitude", "longitude"]]), k=1)
    d = d.assign(dist_km=dist[:, 0] * R_KM)
    d["site_id"] = np.where(d.dist_km <= max_km, s.site_id.values[idx[:, 0]], -1)
    return d


def haversine_km(la1, lo1, la2, lo2):
    """Great-circle distance in km (works on scalars and numpy arrays)."""
    la1, lo1, la2, lo2 = map(np.radians, [la1, lo1, la2, lo2])
    a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * R_KM * np.arcsin(np.sqrt(a))


def clear_pass_signal(d: pd.DataFrame, site_ids: list[int], ref_km: float | None = None,
                      ref_min_share: float | None = None) -> pd.DataFrame:
    """One row per clear pass: was the target detected, and its summed FRP (MW, 0 if not)."""
    cfg = _cfg()
    ref_km = cfg["ref_km"] if ref_km is None else ref_km
    ref_min_share = cfg["ref_min_share"] if ref_min_share is None else ref_min_share
    s = eog_monthly.sites().set_index("site_id")
    la, lo = s.loc[site_ids, "lat"].mean(), s.loc[site_ids, "lon"].mean()
    near = s[(haversine_km(la, lo, s.lat, s.lon) < ref_km) & (~s.index.isin(site_ids))].index
    freq = d[d.site_id.isin(near)].groupby("site_id").pass_id.nunique()
    ref = freq[freq >= ref_min_share * freq.max()].index if len(freq) else freq.index
    if len(ref) < cfg["min_ref_flares"]:
        warnings.warn(f"Cloud proxy for sites {site_ids} rests on {len(ref)} reference flare(s): fragile",
                      stacklevel=2)
    clear = d[d.site_id.isin(ref)][["pass_id", "date"]].drop_duplicates()
    det = d[d.site_id.isin(site_ids)].groupby("pass_id").frp.sum()
    clear["detected"] = clear.pass_id.isin(det.index)
    clear["frp"] = clear.pass_id.map(det).fillna(0.0)
    clear.attrs["n_reference_flares"] = len(ref)
    return clear


def monthly_signal(clear: pd.DataFrame, min_passes: int | None = None) -> pd.DataFrame:
    """Monthly mean FRP per clear pass and detection rate, from clear_pass_signal output."""
    min_passes = _cfg()["min_clear_passes"] if min_passes is None else min_passes
    m = (clear.assign(date=clear.date.dt.to_period("M").dt.to_timestamp())
         .groupby("date").agg(heat=("frp", "mean"), det_rate=("detected", "mean"), passes=("frp", "size")))
    return m[m.passes >= min_passes].reset_index()
