"""Systematic outage / start-up alarms on EOG Nightfire monthly data (2012 to May 2024).

Unit of analysis is a field (EOG 'complex', Etame platforms + former FPSO merged), not a site:
sites of one field go dark together, and pooling their clear observations gives the test power.

Three corrections, each found to matter:
  1. Missing months. EOG lists a site-month only when the flare was detected, so a month with zero
     detections has no row and a full outage would be invisible. If the site was active in the previous
     3 months, a missing month becomes k=0 with n = median clear observations of sites within 100 km.
  2. Common mode. Detection drops Gabon-wide some months (October is ~1/3 lower everywhere: cloud and
     smoke the cloud mask lets through). Each field's expected rate is scaled by the median ratio
     (rate / own baseline) of the other fields that month.
  3. Two-month window. Each month is tested alone and pooled with the previous month (alpha split).

Alarm: 'drop' if a field with baseline detection rate >= 0.5 falls below its expected rate at
p < alpha; 'rise' if a field with baseline <= 0.15 lights up (>= 2 detections) at p < alpha.
Baseline = previous 12 months, excluding the tested window. Only past data is used (no look-ahead).
"""
import numpy as np
import pandas as pd
from scipy.stats import binom

from . import eog_monthly, firms
from .config import DATA

MERGE = {"C25": "C01"}  # former Etame FPSO site belongs to the Etame field
NAMES = {"C01": "Etame", "C28": "Dussafu", "C11": "Ezanga", "C03": "Rabi", "C19": "Atora", "C13": "PG2", "C09": "Diga5"}


def site_matrices(fill_missing: bool = True):
    m = pd.read_csv(DATA / "reference" / "gabon_monthly_2012_2024.csv")
    s = eog_monthly.sites()
    m = m[m.site_id.isin(s.site_id)].copy()
    m["month"] = pd.PeriodIndex(m.month, freq="M")
    m["k"] = (m.detect_rate_clear * m.clear_obs).round()
    months = pd.period_range(m.month.min(), m.month.max(), freq="M")
    K = m.pivot_table(index="month", columns="site_id", values="k").reindex(months)
    N = m.pivot_table(index="month", columns="site_id", values="clear_obs").reindex(months)
    s = s.set_index("site_id")
    if fill_missing:
        ids = list(N.columns)
        la, lo = s.loc[ids, "lat"].to_numpy(float), s.loc[ids, "lon"].to_numpy(float)
        dist = firms.haversine_km(la[:, None], lo[:, None], la[None, :], lo[None, :])
        recent = N.notna().rolling(3, min_periods=1).max().shift(1).fillna(0).astype(bool)
        for j, c in enumerate(ids):
            nb = [ids[i] for i in range(len(ids)) if i != j and dist[j, i] < 100]
            if not nb:
                continue
            est = N[nb].median(axis=1)
            miss = N[c].isna() & recent[c] & est.notna()
            N.loc[miss, c] = est[miss].round()
            K.loc[miss, c] = 0
    return K.fillna(0), N.fillna(0), s


def field_matrices(K, N, s):
    comp = s.complex.astype(str).replace(MERGE)
    groups = {c: list(g.index) for c, g in comp.groupby(comp)}
    KU = pd.DataFrame({g: K[ids].sum(axis=1) for g, ids in groups.items()})
    NU = pd.DataFrame({g: N[ids].sum(axis=1) for g, ids in groups.items()})
    return KU, NU


def alarms(KU, NU, base_m=12, alpha=0.01, p_on=0.5, p_off=0.15, nmin=2, common_mode=True):
    out = []
    for w in (1, 2):
        kw, nw = KU.rolling(w).sum(), NU.rolling(w).sum()
        base = (KU.rolling(base_m).sum().shift(w) + 0.5) / (NU.rolling(base_m).sum().shift(w) + 1)
        ratio = ((kw / nw.where(nw > 0)) / base).where((base >= 0.6) & (nw >= 3))
        for u in KU.columns:
            r = ratio.drop(columns=[u])
            v, cnt = r.median(axis=1).clip(0.05, 1.2), r.notna().sum(axis=1)
            for t in KU.index[base_m + w:]:
                n, k, b = nw.at[t, u], kw.at[t, u], base.at[t, u]
                if n < nmin or np.isnan(b):
                    continue
                p = min(b * (v[t] if common_mode and cnt[t] >= 3 else 1.0), 0.99)
                if b >= p_on and binom.cdf(k, n, p) < alpha / 2:
                    out.append((u, t, "drop", w, b, p, k, n))
                elif b <= p_off and k >= 2 and binom.sf(k - 1, n, max(p, 0.02)) < alpha / 2:
                    out.append((u, t, "rise", w, b, p, k, n))
    a = pd.DataFrame(out, columns=["unit", "month", "kind", "window", "base", "expected", "k", "n"])
    a = a.sort_values(["unit", "month", "window"]).drop_duplicates(["unit", "month", "kind"])
    return a.assign(field=a.unit.map(NAMES)).reset_index(drop=True)


def episodes(a: pd.DataFrame) -> list:
    """Merge alarms in consecutive months (same unit and kind) into episodes: list of index lists."""
    eps = []
    for _, g in a.sort_values("month").groupby(["unit", "kind"]):
        cur = []
        for i, m in zip(g.index, g.month):
            if cur and (m - a.at[cur[-1], "month"]).n > 1:
                eps.append(cur)
                cur = []
            cur.append(i)
        if cur:
            eps.append(cur)
    return eps


def score(truth: pd.DataFrame, a: pd.DataFrame, fields=("Etame", "Dussafu", "Ezanga")):
    """Recall over truth events and precision over alarm episodes, on the given fields.

    An event is caught if an alarm of the right kind ('rise' for start-ups, 'drop' otherwise) falls in
    its months or the month after. An episode is a true alarm if it contains such an alarm.
    """
    a = a[a.field.isin(fields)]
    matched, hits = set(), 0
    for _, e in truth[truth.field.isin(fields)].iterrows():
        kind = "rise" if e.kind == "startup" else "drop"
        win = pd.period_range(e.start.to_period("M"), e.end.to_period("M") + 1, freq="M")
        m = a[(a.field == e.field) & (a.kind == kind) & a.month.isin(win)]
        if len(m):
            hits += 1
            matched |= set(m.index)
    eps = episodes(a)
    good = sum(1 for ep in eps if set(ep) & matched)
    return {"caught": hits, "events": int(truth.field.isin(fields).sum()), "true_episodes": good, "episodes": len(eps)}


def permutation(truth, a, active, n=2000, seed=0):
    """Same events (same durations) dropped at random dates within each field's active period."""
    rng = np.random.default_rng(seed)
    res = []
    for _ in range(n):
        t = truth.copy()
        for j, e in t.iterrows():
            lo, hi = active[e.field]
            st = (lo + int(rng.integers(0, (hi - lo).n))).to_timestamp() + pd.Timedelta(days=int(rng.integers(0, 28)))
            t.at[j, "end"] = st + (e.end - e.start)
            t.at[j, "start"] = st
        res.append(score(t, a))
    return pd.DataFrame(res)
