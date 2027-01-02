"""rule-v3: rule-v2 with three changes meant to cut false alarms. Protocol: docs/RULE_V3.md.

Fixed on 2 Jan 2027, before any night of its test period was downloaded. Do not edit: a change is a new rule.
  haze   the sightings expected in the last 28 days follow how well the neighbouring flares were seen on the same passes
  hot    only detections at or above 1,400 K count
  hold   the drop must hold for 7 days in a row; the alarm is dated on the 7th day
Everything else is rule-v2 (and so rule-v1): clear-pass proxy, windows, threshold, merging of alarm days. Drops only.
The three were chosen together by analysis/rule_v3_design.py on nights already scored with rule-v2.
"""
import numpy as np
import pandas as pd

from . import firms, nightly, rule_v2

RULE = "rule-v3"
MIN_TEMP_K = 1400
HOLD = 7
P = dict(rule_v2.PARAMS)


def field_passes(det, passes, s):
    """rule_v2.field_passes, line for line, but keeps 'vis' (share of active neighbours seen on that pass)."""
    units = sorted(s.unit.unique())
    passes = passes.sort_values(["date", "satellite"]).reset_index(drop=True)
    pidx = {p: i for i, p in enumerate(passes.pass_id)}
    ids = s.site_id.to_numpy(int)
    sidx = {v: i for i, v in enumerate(ids)}
    D = np.zeros((len(passes), len(ids)), bool)
    dd = det[det.site_id.isin(sidx) & det.pass_id.isin(pidx)]
    D[dd.pass_id.map(pidx).to_numpy(int), dd.site_id.map(sidx).to_numpy(int)] = True
    U = np.zeros((len(passes), len(units)), bool)
    for j, u in enumerate(units):
        U[:, j] = D[:, (s.unit == u).to_numpy()].any(axis=1)
    day = pd.DataFrame(U, index=passes.date).groupby(level=0).max()
    day = day.reindex(pd.date_range(day.index.min(), day.index.max()), fill_value=False).astype(int)
    act = (day.rolling(P["act_days"], min_periods=1).sum().shift(1).fillna(0) >= 3).loc[passes.date].to_numpy()
    cen = s.groupby("unit")[["lat", "lon"]].mean().loc[units]
    la, lo = cen.lat.to_numpy(float), cen.lon.to_numpy(float)
    dist = firms.haversine_km(la[:, None], lo[:, None], la[None, :], lo[None, :])
    elig = (dist < P["ref_km"]) & ~np.eye(len(units), dtype=bool)
    nref = act.astype(int) @ elig.T.astype(int)
    ndet = (act & U).astype(int) @ elig.T.astype(int)
    with np.errstate(invalid="ignore", divide="ignore"):
        vis = ndet / nref
    pi, ui = np.nonzero((nref >= 1) & (vis >= P["vis_min"]))
    return pd.DataFrame({"date": passes.date.values[pi], "satellite": passes.satellite.values[pi],
                         "unit": np.array(units)[ui], "detected": U[pi, ui], "vis": vis[pi, ui]})


def at_most(k, probs) -> float:
    """P(at most k sightings) when each pass has its own probability."""
    d = np.array([1.0])
    for q in probs:
        d = np.convolve(d, [1 - q, q])
    return float(d[: int(k) + 1].sum())


def haze_alarms(cl) -> pd.DataFrame:
    """nightly.alarms (drops only) with a probability per pass: the flare's usual share of its neighbours' visibility."""
    out, W, B = [], pd.Timedelta(days=P["win"]), pd.Timedelta(days=P["base_days"])
    for u, g in cl.sort_values("date").groupby("unit"):
        t, y, v = g.date.to_numpy("datetime64[ns]"), g.detected.to_numpy(float), g.vis.to_numpy(float)
        Y, V = np.r_[0, y.cumsum()], np.r_[0, v.cumsum()]
        for d in pd.date_range(g.date.min(), g.date.max()):
            hi, mid, lo = (np.searchsorted(t, np.datetime64(x), side="right") for x in (d, d - W, d - W - B))
            n, nb = hi - mid, mid - lo
            if n < P["nmin"] or nb < 20 or (Y[mid] - Y[lo] + .5) / (nb + 1) < P["p_on"]:
                continue
            c = (Y[mid] - Y[lo] + .5) / (V[mid] - V[lo] + .5)
            k, q = Y[hi] - Y[mid], np.clip(c * v[mid:hi], .02, .98)
            if k < q.sum() and at_most(k, q) < P["alpha"]:
                out.append((u, d, "drop", c, k, n))
    a = pd.DataFrame(out, columns=["unit", "date", "kind", "base", "k", "n"])
    return a.assign(field=a.unit)


def hold(a, days=HOLD) -> pd.DataFrame:
    """Keep an alarm day only if the alarm condition was also true on each of the previous days-1 days."""
    a = a.sort_values(["unit", "kind", "date"]).reset_index(drop=True)
    new = (a.date.diff() != pd.Timedelta(days=1)) | (a.unit != a.unit.shift()) | (a.kind != a.kind.shift())
    return a[a.groupby(new.cumsum()).cumcount() >= days - 1].reset_index(drop=True)


def run(det, passes, s):
    """(clear passes, drop episodes). det: site_id, pass_id, date, already limited to detections at MIN_TEMP_K or more."""
    cl = field_passes(det, passes, s)
    e = nightly.episodes(hold(haze_alarms(cl)), P["maxgap"])
    return cl, e.assign(start=pd.to_datetime(e.start), end=pd.to_datetime(e.end))
