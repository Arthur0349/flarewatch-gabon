"""Step 2: group detections into persistent flare sites with DBSCAN."""
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

from .config import load_settings

EARTH_RADIUS_KM = 6371.0


def assign_sites(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (detections with site_id, one row per site).

    site_id = -1 means noise (isolated detection, not a persistent flare).
    """
    s = load_settings()
    c, f = s["clustering"], s["filters"]
    coords = np.radians(df[["lat", "lon"]].to_numpy())
    labels = DBSCAN(
        eps=c["eps_km"] / EARTH_RADIUS_KM,
        min_samples=c["min_samples"],
        metric="haversine",
    ).fit_predict(coords)
    df = df.assign(site_id=labels)

    sites = (
        df[df.site_id >= 0]
        .groupby("site_id")
        .agg(lat=("lat", "median"), lon=("lon", "median"),
             nights=("date", "nunique"), mean_temp_k=("temp_k", "mean"),
             mean_rh_mw=("radiant_heat_mw", "mean"),
             first_seen=("date", "min"), last_seen=("date", "max"))
        .reset_index()
    )
    sites = sites[sites.nights >= f["min_nights_per_site"]]
    df.loc[~df.site_id.isin(sites.site_id), "site_id"] = -1
    return df, sites.reset_index(drop=True)
