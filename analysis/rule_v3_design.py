"""Design step for a new alarm (rule-v3, draft). Compares 8 fixed variants on nights ALREADY scored with rule-v2.

    PYTHONPATH=src:analysis python ~/Desktop/rule_v3_design.py

Run from the repository folder. Nothing is downloaded or sent, no file of the repository is changed, no alarm date is shown:
only totals are printed. Files from before 1 Feb 2025 or after 4 Dec 2026 are left out of every figure.

The variants are every combination of three on/off changes to rule-v2, written down before this script was run:
  haze   the number of sightings expected in the last 28 days follows how well the NEIGHBOURING flares were seen on the same
         passes (rule-v2 expects the same share on a barely clear pass as on a perfectly clear one)
  hot    only detections at or above 1,400 K count
  hold   the drop must hold for 7 days in a row; the alarm is dated on the 7th day
Choice, also fixed in advance: among variants catching at least 5 of the design stops (what rule-v2 caught), the one with
the fewest drops per 1,000 testable days on the unscored flares; within 10% of the best, the one with the fewest changes.
"""
import itertools
import sys

import nightfire_backtest as b
import numpy as np
import pandas as pd

from flarewatch import firms, nightly, rule_v2, vnf

P = rule_v2.PARAMS
HOLD = 7
VARIANTS = list(itertools.product((False, True), repeat=3))          # haze, hot, hold
MIN_CAUGHT = 5


def name(v):
    return "+".join(n for n, on in zip(("haze", "hot", "hold"), v) if on) or "rule-v2"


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


def drops(cl, haze, held) -> pd.DataFrame:
    a = haze_alarms(cl) if haze else nightly.alarms(cl, P["win"], P["base_days"], P["alpha"], P["p_on"], P["p_off"], P["nmin"])
    a = a[a.kind == "drop"]
    e = nightly.episodes(hold(a) if held else a, P["maxgap"])
    return e.assign(start=pd.to_datetime(e.start), end=pd.to_datetime(e.end))      # dates even when there is no drop


def evaluate(ev, data, sites, scored, left_out, passes) -> pd.DataFrame:
    """data: {hot: {country: detections}}. One line of totals per variant."""
    rows, cls = [], {(h, c): field_passes(d, passes, sites[c]) for h, x in data.items() for c, d in x.items()}
    days = {k: b.testable_days(cl) for k, cl in cls.items()}
    for v in VARIANTS:
        haze, hot, held = v
        runs = {c: (drops(cls[hot, c], haze, held).reset_index(drop=True), days[hot, c]) for c in sites}
        r = b.score(ev, runs, scored, left_out)
        nd = nt = rain = rain_t = 0
        for c, (d, t) in runs.items():
            off = [*scored[c], *left_out]
            d = d[~d.unit.isin(off) & (d.start >= b.SCORE_FROM)]
            t = t[~t.unit.isin(off) & (t.date >= b.SCORE_FROM)]
            nd, nt = nd + len(d), nt + len(t)
            rain, rain_t = rain + d.start.dt.month.between(5, 10).sum(), rain_t + t.date.dt.month.between(5, 10).sum()
        months = sum((t[t.unit.isin(scored[c]) & (t.date >= b.SCORE_FROM)].shape[0]) for c, (_, t) in runs.items()) / 30.4
        rows.append({"variant": name(v), "changes": sum(v), "observable": r["observable"], "caught": r["caught"],
                     "chance": round(r["expected"], 1), "p": round(r["p"], 3), "alarms": r["alarms"], "matched": r["matched"],
                     "testable_months": round(months), "ctl_drops": nd, "ctl_days": nt, "ctl_per_1000d": round(1000 * nd / max(nt, 1), 2),
                     "ctl_May_Oct": round(1000 * rain / max(rain_t, 1), 2),
                     "ctl_Nov_Apr": round(1000 * (nd - rain) / max(nt - rain_t, 1), 2), "seam": round(r["seam_ratio"], 2)})
    return pd.DataFrame(rows)


def choose(t) -> str:
    ok = t[t.caught >= MIN_CAUGHT]
    if ok.empty:
        return "none"
    ok = ok[ok.ctl_per_1000d <= 1.1 * ok.ctl_per_1000d.min()]
    return ok.sort_values(["changes", "ctl_per_1000d"]).variant.iloc[0]


def main() -> int:
    early = [p.name for p in rule_v2.RAW.glob("VNF_*") if vnf.NAME.search(p.name) and vnf.parse_name(p)["night"] < b.FIRST]
    ng = b.sites_ng()
    units = {u: f for u, f in ng.dropna(subset=["field"])[["unit", "field"]].itertuples(index=False) if f in b.NIGERIA}
    left_out = set(ng.dropna(subset=["field"]).unit) - set(units)
    scored = {"Gabon": b.GABON, "Nigeria": units}
    code = {f: (c, u) for c, d in scored.items() for u, f in d.items()}
    ev = pd.read_csv(b.EVENTS, parse_dates=["start", "end"])
    ev = ev.assign(country=[code[f][0] for f in ev.field], unit=[code[f][1] for f in ev.field])
    data = {}
    for hot in (False, True):
        k = 1400 if hot else None
        det, passes = b.keep(*rule_v2.load(min_temp_k=k))
        data[hot] = {"Gabon": det, "Nigeria": b.load_ng(ng, min_temp_k=k)}
    t = evaluate(ev, data, {"Gabon": rule_v2.sites(), "Nigeria": ng}, scored, left_out, passes)
    print(f"rule-v3 design, {len(passes)} nights. Files held from before Feb 2025 (left out of the totals): {len(early)}\n")
    print(t.to_string(index=False))
    r = t.iloc[0]
    same = (r.observable, r.caught, r.alarms, r.matched) == (8, 5, 17, 5)
    print("\nCheck: the rule-v2 line", "matches" if same else "DOES NOT MATCH", "the score of 2 January (8, 5, 17, 5).")
    print("Chosen by the fixed criterion:", choose(t))
    return 0


if __name__ == "__main__":
    sys.exit(main())
