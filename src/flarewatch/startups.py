"""Find field start-ups in FIRMS night detections.

Two signals a new field can leave:
  new_clusters   a new persistent hot spot away from every known flare (its own new flare)
  step_changes   a known flare that gets much busier (new oil processed at an existing facility)
"""
import warnings

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN
from sklearn.neighbors import BallTree

from . import eog_monthly, firms

R_KM = 6371.0


def _nearest_site(lat, lon) -> pd.DataFrame:
    s = eog_monthly.sites()
    bt = BallTree(np.radians(s[["lat", "lon"]]), metric="haversine")
    dist, idx = bt.query(np.radians(np.c_[lat, lon]), k=1)
    return pd.DataFrame({"near_site": s.site_id.values[idx[:, 0]], "near_complex": s.complex.values[idx[:, 0]],
                         "near_km": dist[:, 0] * R_KM})


def new_clusters(d: pd.DataFrame, start, end, eps_km: float = 1.0, min_nights: int = 8,
                 min_months: int = 2) -> pd.DataFrame:
    """Persistent hot spots NOT matched to a catalog site whose first detection falls in [start, end].

    Clusters are built on the whole record, so a spot already burning before `start` is not 'new'.
    """
    u = d[d.site_id == -1]
    if u.empty:
        return pd.DataFrame()
    lab = DBSCAN(eps=eps_km / R_KM, min_samples=3, metric="haversine", algorithm="ball_tree").fit_predict(
        np.radians(u[["latitude", "longitude"]]))
    u = u.assign(cluster=lab)[lab >= 0]
    g = u.groupby("cluster").agg(lat=("latitude", "mean"), lon=("longitude", "mean"), first=("date", "min"),
                                 last=("date", "max"), nights=("acq_date", "nunique"),
                                 months=("date", lambda x: x.dt.to_period("M").nunique()),
                                 median_frp_mw=("frp", "median"))
    g = g[(g["first"] >= pd.Timestamp(start)) & (g["first"] <= pd.Timestamp(end))
          & (g.nights >= min_nights) & (g.months >= min_months)]
    if g.empty:
        return g.reset_index(drop=True)
    g = g.reset_index(drop=True)
    return pd.concat([g, _nearest_site(g.lat, g.lon)], axis=1).sort_values("nights", ascending=False)


def step_changes(d: pd.DataFrame, when, months: int = 6, min_passes: int = 10) -> pd.DataFrame:
    """For every catalog oil site: detection rate and heat per clear pass, `months` before vs after `when`."""
    t = pd.Timestamp(when)
    before = (t - pd.DateOffset(months=months), t)
    after = (t + pd.DateOffset(months=1), t + pd.DateOffset(months=months + 1))  # skip the start-up month
    rows = []
    s = eog_monthly.sites()
    for r in s.itertuples():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            c = firms.clear_pass_signal(d, [r.site_id])
        b = c[(c.date >= before[0]) & (c.date < before[1])]
        a = c[(c.date >= after[0]) & (c.date < after[1])]
        if len(b) < min_passes or len(a) < min_passes:
            continue
        rows.append({"site_id": r.site_id, "complex": r.complex, "lat": r.lat, "lon": r.lon,
                     "passes_before": len(b), "passes_after": len(a),
                     "det_before": b.detected.mean(), "det_after": a.detected.mean(),
                     "frp_before": b.frp.mean(), "frp_after": a.frp.mean()})
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["frp_change"] = out.frp_after - out.frp_before
    out["det_change"] = out.det_after - out.det_before
    return out.sort_values("frp_change", ascending=False).reset_index(drop=True)
