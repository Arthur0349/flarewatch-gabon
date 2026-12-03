"""Nightly outage / start-up alarms per field from NASA FIRMS (VIIRS 375 m), 2012 onwards.

For each night pass and field (EOG complex; Etame platforms + former FPSO merged):
  detected  any of the field's flare sites seen on that pass
  clear     at least 25% of the other ACTIVE fields within 250 km were seen on that pass
            (active = seen on >= 3 nights in the previous 60 days, past data only)
Alarm: over a rolling window (default 28 days) of clear passes, 'drop' if a field whose baseline rate
(previous 120 days, before the window) is >= 0.4 falls to a binomial p < alpha; 'rise' if a field with
baseline <= 0.08 is seen on >= 3 clear passes at p < alpha. Alarms on consecutive days merge into episodes.

Known limits (docs/RESULTS_v3.md): faint flares (FIRMS sees Ezanga on ~28% of clear passes) and
stops shorter than about a week are not detectable; most false alarms fall in the Sep-Nov cloudy season.
"""
import numpy as np
import pandas as pd
from scipy.stats import binom

from . import eog_monthly, firms

MERGE = {"C25": "C01"}  # former Etame FPSO site belongs to the Etame field
NAMES = {"C01": "Etame", "C28": "Dussafu", "C11": "Ezanga", "C03": "Rabi", "C19": "Atora", "C13": "PG2", "C09": "Diga5"}


def field_passes(det, passes, ref_km=250, act_days=60, vis_min=0.25):
    """One row per (clear pass, field): was any of the field's flare sites detected."""
    s = eog_monthly.sites().reset_index(drop=True)
    s["unit"] = s.complex.astype(str).replace(MERGE)
    units = sorted(s.unit.unique())
    passes = passes.sort_values(["date", "satellite"]).reset_index(drop=True)
    pidx = {p: i for i, p in enumerate(passes.pass_id)}
    ids = s.site_id.to_numpy(int)
    sidx = {v: i for i, v in enumerate(ids)}
    D = np.zeros((len(passes), len(ids)), bool)
    dd = det[det.site_id.isin(sidx)]
    D[dd.pass_id.map(pidx).values, dd.site_id.map(sidx).values] = True
    U = np.zeros((len(passes), len(units)), bool)
    for j, u in enumerate(units):
        U[:, j] = D[:, (s.unit == u).to_numpy()].any(axis=1)
    # a field is 'active' if seen on >= 3 nights in the previous act_days (past only)
    day = pd.DataFrame(U, index=passes.date).groupby(level=0).max()
    day = day.reindex(pd.date_range(day.index.min(), day.index.max()), fill_value=False).astype(int)
    act = (day.rolling(act_days, min_periods=1).sum().shift(1).fillna(0) >= 3).loc[passes.date].to_numpy()
    cen = s.groupby("unit")[["lat", "lon"]].mean().loc[units]
    la, lo = cen.lat.to_numpy(float), cen.lon.to_numpy(float)
    dist = firms.haversine_km(la[:, None], lo[:, None], la[None, :], lo[None, :])
    elig = (dist < ref_km) & ~np.eye(len(units), dtype=bool)
    nref = act.astype(int) @ elig.T.astype(int)
    ndet = (act & U).astype(int) @ elig.T.astype(int)
    with np.errstate(invalid="ignore", divide="ignore"):
        vis = ndet / nref
    pi, ui = np.nonzero((nref >= 1) & (vis >= vis_min))
    return pd.DataFrame({"date": passes.date.values[pi], "satellite": passes.satellite.values[pi],
                         "unit": np.array(units)[ui], "detected": U[pi, ui]})


def alarms(cl, win=28, base_days=120, alpha=0.005, p_on=0.4, p_off=0.08, nmin=4):
    out = []
    for u, g in cl.groupby("unit"):
        daily = g.groupby("date").agg(k=("detected", "sum"), n=("detected", "size"))
        daily = daily.reindex(pd.date_range(daily.index.min(), daily.index.max()), fill_value=0)
        kw, nw = daily.k.rolling(win).sum(), daily.n.rolling(win).sum()
        kb, nb = daily.k.rolling(base_days).sum().shift(win), daily.n.rolling(base_days).sum().shift(win)
        b = (kb + 0.5) / (nb + 1)
        ok = (nw >= nmin) & (nb >= 20)
        drop = ok & (b >= p_on) & (binom.cdf(kw, nw, b) < alpha)
        rise = ok & (b <= p_off) & (kw >= 3) & (binom.sf(kw - 1, nw, np.maximum(b, 0.03)) < alpha)
        for kind, m in (("drop", drop), ("rise", rise)):
            for t in daily.index[m.fillna(False).to_numpy()]:
                out.append((u, t, kind, b[t], kw[t], nw[t]))
    a = pd.DataFrame(out, columns=["unit", "date", "kind", "base", "k", "n"])
    a["field"] = a.unit.map(NAMES)
    return a


def episodes(a, maxgap=7):
    """Merge alarm days less than maxgap days apart (same field and kind) into episodes."""
    eps = []
    for (u, k), g in a.sort_values("date").groupby(["unit", "kind"]):
        cur = []
        for d in g.date:
            if cur and (d - cur[-1]).days > maxgap:
                eps.append((u, k, cur[0], cur[-1]))
                cur = []
            cur.append(d)
        if cur:
            eps.append((u, k, cur[0], cur[-1]))
    e = pd.DataFrame(eps, columns=["unit", "kind", "start", "end"])
    e["field"] = e.unit.map(NAMES)
    return e


def score(truth, eps, fields=("Etame", "Dussafu", "Ezanga"), pre=3, post=21):
    """(events caught, events, episodes matching an event, episodes, [(field, event start, first alarm)])."""
    eps = eps[eps.field.isin(fields)].reset_index(drop=True)
    tr = truth[truth.field.isin(fields) & (truth.kind != "partial")]  # partial curtailments: context only
    hit, good, lead = 0, set(), []
    for _, e in tr.iterrows():
        kind = "rise" if e.kind == "startup" else "drop"
        m = eps[(eps.field == e.field) & (eps.kind == kind) & (eps.start <= e.end + pd.Timedelta(days=post))
                & (eps.end >= e.start - pd.Timedelta(days=pre))]
        if len(m):
            hit += 1
            good |= set(m.index)
            lead.append((e.field, e.start.date(), m.start.min().date()))
    return hit, len(tr), len(good), len(eps), lead


def permutation(truth, eps, active, n=1000, seed=1, **kw):
    """Score of the same events (same durations) placed at random dates in each field's active period."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        t = truth.copy()
        for j, r in t.iterrows():
            lo, hi = map(pd.Timestamp, active[r.field])
            dur = r.end - r.start
            st = lo + pd.Timedelta(days=int(rng.integers(0, (hi - lo - dur).days)))
            t.at[j, "start"], t.at[j, "end"] = st, st + dur
        h, _, g, ne, _ = score(t, eps, **kw)
        out.append((h, g / max(ne, 1)))
    return pd.DataFrame(out, columns=["caught", "precision"])
