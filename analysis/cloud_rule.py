"""Cloud-aware alarm, exploratory. Settings and decision are fixed in docs/CLOUD_RULE.md.

python analysis/cloud_rule.py            # coverage only: no alarm is computed
python analysis/cloud_rule.py --score    # the single scoring run; refuses while cloud months are missing
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from flarewatch import clouds, eog_monthly, live, nightly, nulls  # noqa: E402
from flarewatch.config import DATA  # noqa: E402

EDGES = [0.1, 0.3, 0.5, 0.7, 0.9]
WEIGHTS = np.array([0.09, 0.33, 0.65, 0.76, 0.79, 1.0])
WIN, BASE, ALPHA, P_ON, P_OFF, MIN_WEIGHT = 28, 120, 0.005, 0.40, 0.08, 20
FIRST, LAST = pd.Timestamp("2023-09-01"), pd.Timestamp("2026-12-31")
START = FIRST + pd.Timedelta(days=WIN + BASE)
FIELDS = ("Etame", "Dussafu", "Ezanga")


def weight(csc):
    return WEIGHTS[np.searchsorted(EDGES, np.asarray(csc, float), side="left")]


def overpasses(cloud, det, sites):
    """One row per (satellite overpass, unit): time, visibility weight, seen."""
    s = sites.assign(unit=sites.complex.astype(str).replace(nightly.MERGE))[["site_id", "unit"]]
    c = cloud.dropna(subset=["ring_csc"]).merge(s, on="site_id").sort_values("granule_start")
    c = c[c.granule_start.between(FIRST, LAST + pd.Timedelta(days=1), inclusive="left")]
    t = c[["satellite", "granule_start"]].drop_duplicates().sort_values(["satellite", "granule_start"])
    t["op"] = (t.groupby("satellite").granule_start.diff().gt(pd.Timedelta(minutes=30))
               | (t.satellite != t.satellite.shift())).cumsum()
    c = c.merge(t, on=["satellite", "granule_start"])
    c["x"] = c.ring_csc * c.ring_px
    o = c.groupby(["op", "satellite", "unit"]).agg(first=("granule_start", "min"), last=("granule_start", "max"),
                                                   x=("x", "sum"), px=("ring_px", "sum")).reset_index()
    o["w"] = weight(o.x / o.px)
    d = det.merge(s, on="site_id")
    d["time"] = pd.to_datetime(d.acq_date + " " + d.acq_time.astype(str).str.zfill(4), format="%Y-%m-%d %H%M")
    m = o[["op", "satellite", "unit", "first", "last"]].merge(d[["satellite", "unit", "time"]], on=["satellite", "unit"])
    tol = pd.Timedelta(minutes=15)
    hit = m[(m.time >= m["first"] - tol) & (m.time <= m["last"] + tol)][["op", "unit"]].drop_duplicates()
    o = o.merge(hit.assign(seen=True), on=["op", "unit"], how="left")
    o["seen"] = o.seen.eq(True)
    o["date"] = o["first"].dt.normalize()
    return o[["date", "satellite", "unit", "w", "seen"]]


def count_dist(p):
    """Exact distribution of the number of sightings when overpass i has chance p[i]."""
    f = np.array([1.0])
    for q in p:
        f = np.convolve(f, [1 - q, q])
    return f


def alarms(o):
    out = []
    for u, g in o.groupby("unit"):
        g = g.sort_values("date")
        day, w, seen = g.date.to_numpy(), g.w.to_numpy(), g.seen.to_numpy()
        for t in pd.date_range(max(g.date.min() + pd.Timedelta(days=WIN + BASE), START), min(g.date.max(), LAST)):
            t1 = np.datetime64(t)
            t0 = t1 - np.timedelta64(WIN, "D")
            cur = (day > t0) & (day <= t1)
            old = (day > t0 - np.timedelta64(BASE, "D")) & (day <= t0)
            if not cur.any() or w[old].sum() < MIN_WEIGHT:
                continue
            b, k = min(seen[old].sum() / w[old].sum(), 0.98), int(seen[cur].sum())
            if b >= P_ON and count_dist(b * w[cur])[:k + 1].sum() < ALPHA:
                out.append((u, t, "drop", b, k, int(cur.sum())))
            elif b <= P_OFF and k >= 3 and count_dist(max(b, 0.03) * w[cur])[k:].sum() < ALPHA:
                out.append((u, t, "rise", b, k, int(cur.sum())))
    return pd.DataFrame(out, columns=["unit", "date", "kind", "base", "k", "n"])


def coverage(cloud):
    n = cloud[cloud.date.between(FIRST, LAST)].groupby([cloud.date.dt.to_period("M"), "satellite"]).date.nunique().unstack()
    n = n.reindex(pd.period_range(FIRST, LAST, freq="M")).fillna(0).astype(int)
    n["nights"] = cloud.groupby(cloud.date.dt.to_period("M")).date.nunique().reindex(n.index).fillna(0).astype(int)
    return n


def report(name, eps, truth, active):
    e = eps[(eps.start >= START) & (eps.start <= LAST)].reset_index(drop=True)
    h, n, good, ne, lead = nightly.score(truth, e)
    print(f"\n== {name}: caught {h} of {n}; {ne} alarms on the three fields, {ne - good} unmatched")
    for how in ("season", "uniform"):
        r = nulls.matched_permutation(truth, e, active, how=how, n=2000)
        print(f"   {how} chance {r.caught.mean():.2f}, p = {(r.caught >= h).mean():.3f}")
    print("   caught:", [(f, str(a), str(b)) for f, a, b in lead])
    print(e[e.field.isin(FIELDS)][["field", "kind", "start", "end"]].to_string(index=False))


def main():
    cloud = pd.read_csv(clouds.OUT, parse_dates=["granule_start", "date"])
    n = coverage(cloud)
    missing = [str(m) for m in n.index[n.nights < 20]]
    print(n.to_string())
    print("Months below 20 nights:", ", ".join(missing) or "none")
    if "--score" not in sys.argv:
        return 0
    if missing or "SNPP" not in n or (n.SNPP.loc["2023-09":"2026-10"] < 20).any():
        sys.exit("Not scored: fill the cloud history first (Suomi NPP, 2023-09-01 to 2026-11-02).")
    det, passes = live.load_history()
    det = det[det.site_id > 0]
    passes = passes[["pass_id", "date", "satellite"]].drop_duplicates("pass_id")
    a = alarms(overpasses(cloud, det, eog_monthly.sites()))
    a["field"] = a.unit.map(nightly.NAMES)
    truth = pd.read_csv(DATA / "reference" / "outage_truth.csv", parse_dates=["start", "end"])
    truth = truth[(truth.start >= START) & (truth.start <= LAST) & (truth.found_via != "after_alarm")]
    active = {f: (START, LAST) for f in FIELDS}
    two = ["N20", "SNPP"]
    report("cloud-aware", nightly.episodes(a), truth, active)
    report("rule-v1 as it runs", live.run_alarm(det, passes)[2], truth, active)
    report("rule-v1, NOAA-20 and Suomi NPP only",
           live.run_alarm(det[det.satellite.isin(two)], passes[passes.satellite.isin(two)])[2], truth, active)
    return 0


if __name__ == "__main__":
    sys.exit(main())
