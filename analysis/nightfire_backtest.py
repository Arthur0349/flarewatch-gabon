"""rule-v2, unchanged, on past Nightfire nights. Protocol: docs/NIGHTFIRE_BACKTEST.md (fixed before the data was seen).

    PYTHONPATH=src python analysis/nightfire_backtest.py --check   # are all files there? shows no result
    PYTHONPATH=src python analysis/nightfire_backtest.py           # the single scoring run

Runs on the computer that holds the licensed files. The result is saved in data/raw/ (not committed): it holds alarm
dates built from nightly VNF data. A second scoring run is refused.
"""
import argparse
import hashlib
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from flarewatch import rule_v2, vnf
from flarewatch.config import DATA

FIRST, LAST = pd.Timestamp("2025-02-01"), pd.Timestamp("2026-12-04")   # nights used; rule-v2 went live on 5 Dec 2026
SATS = {"j01": "N20"}                                                # one satellite: see the protocol
SCORE_FROM = FIRST + pd.Timedelta(days=147)                            # first day with a full window and baseline
V40_FROM = pd.Timestamp("2025-12-08")
SEAM = (V40_FROM, V40_FROM + pd.Timedelta(days=146))                   # alarms here compare v40 with some v30 nights
WIDE_SINCE = pd.Timestamp("2027-01-02")                                 # the wider box was installed on 1 Jan 2027
PRE, POST = 3, 21                                                      # days, as in nightly.score
BOX = {"lat": (3.0, 6.0), "lon": (4.0, 8.6)}                           # Nigeria, same box as the earlier FIRMS test
GABON = {"C28": "Dussafu", "C11": "Ezanga"}
NIGERIA = ["Agbami", "Erha", "Bonga", "Usan", "Abo", "Yoho", "Akpo"]
EVENTS = DATA / "reference" / "nightfire_backtest_events.csv"
SITES_NG = DATA / "raw" / "nightfire_backtest_sites.csv"               # EOG catalog extract: local, fixed by its hash
SITES_SHA256 = "f053c9dca2bdabf7c857ebb73e5959c167f010b41a4bec0a1d835254f67e15fd"
RESULT = DATA / "raw" / "nightfire_backtest_result.txt"
MIN_OBSERVABLE, MIN_CAUGHT, MIN_MATCHED, MAX_P, SEAM_RATIO, MAX_GABON_ONLY = 6, 0.5, 0.3, 0.05, 2.0, 10


# ---------------------------------------------------------------- files
def planned() -> set:
    return {(s, d) for s in SATS for d in pd.date_range(FIRST, LAST)}


def fetched_wide(raw) -> set:
    """Nights downloaded since the store covers West Africa (amendment 1): no row outside Gabon then means none existed."""
    f = raw / "ingest_log.csv"
    if not f.exists():
        return set()
    d = pd.read_csv(f)
    d = d[pd.to_datetime(d.ingested_at) >= WIDE_SINCE]
    return {(m["satellite"], m["night"]) for m in map(vnf.parse_name, d.file)}


def check(raw=None) -> tuple[list, list, int]:
    """(nights neither held nor marked absent, nights marked absent, files that still need --widen)."""
    raw = raw or rule_v2.RAW
    codes = {v: k for k, v in SATS.items()}
    held, narrow, wide = set(), 0, fetched_wide(raw)
    for p in sorted(raw.glob("VNF_*")):
        if not vnf.NAME.search(p.name):
            continue
        m = vnf.parse_name(p)
        key = (codes.get(m["satellite"]), m["night"])
        if key not in planned():
            continue
        held.add(key)
        if (m["satellite"], m["night"]) in wide:
            continue
        d = pd.read_csv(p, usecols=["Lat_GMTCO", "Lon_GMTCO"])
        narrow += not ((d.Lat_GMTCO > 2.9) | (d.Lat_GMTCO < -5.0) | (d.Lon_GMTCO < 7.0)).any()
    f = raw / "absent_on_eog.txt"
    marked = {(k[:3], pd.Timestamp(k[4:])) for k in (f.read_text().split() if f.exists() else [])}
    absent = (marked & planned()) - held
    return sorted(planned() - held - absent), sorted(absent), narrow


def keep(det, passes):
    """Only the planned nights and satellites: later nights belong to the live test."""
    p = passes[passes.date.between(FIRST, LAST) & passes.satellite.isin(SATS.values())].reset_index(drop=True)
    return det[det.pass_id.isin(p.pass_id)], p


def sites_ng() -> pd.DataFrame:
    if hashlib.sha256(SITES_NG.read_bytes()).hexdigest() != SITES_SHA256:
        raise SystemExit(f"{SITES_NG.name} is not the list fixed in the protocol.")
    return pd.read_csv(SITES_NG)


def read_box(path) -> pd.DataFrame:
    """One file's detections in the Nigeria box (flarewatch.vnf.read_file does the same for the Gabon box)."""
    meta = vnf.parse_name(path)
    c = {k: v[1 if meta["version"] >= 40 else 0] for k, v in vnf.COLUMNS.items() if k in ("lat", "lon", "temp_k")}
    d = pd.read_csv(path, usecols=list(c.values()), low_memory=False).rename(columns={v: k for k, v in c.items()})
    d = d.apply(pd.to_numeric, errors="coerce").astype(float).replace(vnf.FILL, np.nan)  # float: a file can be empty
    d = d[d.lat.between(*BOX["lat"]) & d.lon.between(*BOX["lon"])]
    return d.assign(date=meta["night"], pass_id=f"{meta['night']:%Y-%m-%d}_{meta['satellite']}")


def load_ng(sites, raw=None, min_temp_k=None, match_km=1.0) -> pd.DataFrame:
    """Detections within match_km of a Nigerian catalog site: rule_v2.load's matching, on another site list."""
    raw = raw or rule_v2.RAW
    files = [p for p in sorted(raw.glob("VNF_*")) if vnf.NAME.search(p.name)]
    files = [p for p in files if FIRST <= vnf.parse_name(p)["night"] <= LAST]
    d = pd.concat([read_box(p) for p in files], ignore_index=True)
    if min_temp_k is not None:
        d = d[d.temp_k >= min_temp_k]
    if d.empty:
        return pd.DataFrame(columns=["site_id", "pass_id", "date"])
    dist, i = BallTree(np.radians(sites[["lat", "lon"]]), metric="haversine").query(np.radians(d[["lat", "lon"]]), k=1)
    d = d.assign(site_id=sites.site_id.to_numpy()[i[:, 0]])[dist[:, 0] * 6371.0 <= match_km]
    return d[["site_id", "pass_id", "date"]].drop_duplicates()


# ---------------------------------------------------------------- scoring
def testable_days(cl) -> pd.DataFrame:
    """Days on which the rule could raise a drop on a unit (same arithmetic as nightly.alarms, before the p-value)."""
    p, out = rule_v2.PARAMS, []
    for u, g in cl.groupby("unit"):
        daily = g.groupby("date").agg(k=("detected", "sum"), n=("detected", "size"))
        daily = daily.reindex(pd.date_range(daily.index.min(), daily.index.max()), fill_value=0)
        nw = daily.n.rolling(p["win"]).sum()
        kb = daily.k.rolling(p["base_days"]).sum().shift(p["win"])
        nb = daily.n.rolling(p["base_days"]).sum().shift(p["win"])
        ok = (nw >= p["nmin"]) & (nb >= 20) & ((kb + 0.5) / (nb + 1) >= p["p_on"])
        out.append(pd.DataFrame({"unit": u, "date": daily.index[ok.to_numpy()]}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["unit", "date"])


def window(e):
    return e.start - pd.Timedelta(days=PRE), e.end + pd.Timedelta(days=POST)


def in_window(frame, col, e):
    lo, hi = window(e)
    return frame[frame[col].between(lo, hi)]


def tail(probs, k) -> float:
    """P(at least k successes) for independent events with these probabilities."""
    d = np.array([1.0])
    for q in probs:
        d = np.convolve(d, [1 - q, q])
    return float(d[k:].sum())


def seam_ratio(runs, scored, left_out=()) -> float:
    """Drops per testable day on the control flares: nights around the version change, over all other nights."""
    c = {True: [0, 0], False: [0, 0]}
    for country, (drops, days) in runs.items():
        for frame, col, j in ((drops, "start", 0), (days, "date", 1)):
            f = frame[~frame.unit.isin([*scored[country], *left_out]) & (frame[col] >= SCORE_FROM)]
            inside = f[col].between(*SEAM)
            c[True][j] += int(inside.sum())
            c[False][j] += int((~inside).sum())
    rate = {k: (v[0] + 0.5) / (v[1] + 1) for k, v in c.items()}
    return rate[True] / rate[False]


def score(events, runs, scored, left_out=()) -> dict:
    """events: country, unit, start, end. runs: {country: (drop episodes, testable days)}. scored: {country: {unit: name}}."""
    ratio = seam_ratio(runs, scored, left_out)
    seam_bad = ratio > SEAM_RATIO
    rows, matched, total = [], set(), 0
    for country, (drops, _) in runs.items():
        d = drops[drops.unit.isin(scored[country]) & (drops.start >= SCORE_FROM)]
        total += int((~d.start.between(*SEAM)).sum()) if seam_bad else len(d)
    for e in events.itertuples():
        drops, days = runs[e.country]
        lo, hi = window(e)
        crosses = lo <= SEAM[1] and hi >= SEAM[0]
        hit = in_window(drops[drops.unit == e.unit], "start", e)
        seen = len(in_window(days[days.unit == e.unit], "date", e)) > 0 and not (seam_bad and crosses)
        ctl = set(in_window(days, "date", e).unit) - set(scored[e.country]) - set(left_out)
        n_hit = len(set(in_window(drops, "start", e).unit) & ctl)
        rows.append({"field": scored[e.country][e.unit], "country": e.country, "start": e.start.date(), "end": e.end.date(),
                     "observable": seen, "caught": bool(seen and len(hit)),
                     "first_alarm": hit.start.min().date() if seen and len(hit) else None,
                     "control": f"{n_hit}/{len(ctl)}", "chance": (n_hit + 1) / (len(ctl) + 2)})
        if seen:
            matched |= {(e.country, i) for i in hit.index}
    t = pd.DataFrame(rows)
    o = t[t.observable]
    caught, p = int(o.caught.sum()), tail(o.chance, int(o.caught.sum())) if len(o) else 1.0
    share = len(matched) / total if total else 0.0
    if len(o) < MIN_OBSERVABLE:
        v = "INCONCLUSIVE: too few observable events"
    elif caught >= MIN_CAUGHT * len(o) and p < MAX_P and share >= MIN_MATCHED:
        v = "PASS"
    else:
        v = "FAIL"
    return {"table": t, "observable": len(o), "caught": caught, "expected": float(o.chance.sum()), "p": p,
            "alarms": total, "matched": len(matched), "share": share, "seam_ratio": ratio, "seam_bad": seam_bad, "verdict": v}


def drops_and_days(det, passes, sites):
    cl, _, eps = rule_v2.run(det, passes, sites)
    return eps[eps.kind == "drop"].reset_index(drop=True), testable_days(cl)


def report(name, r) -> str:
    return "\n".join([
        f"== {name}: {r['verdict']}", r["table"].assign(chance=r["table"].chance.round(2)).to_string(index=False),
        f"caught {r['caught']} of {r['observable']} observable events; by chance {r['expected']:.1f} (p = {r['p']:.3f})",
        f"drop alarms on the scored fields: {r['alarms']}, matching an event: {r['matched']} ({r['share']:.0%})",
        f"version change: control drops {r['seam_ratio']:.2f} times the usual rate"
        + (" (above the limit: that period is left out)" if r["seam_bad"] else ""), ""])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="count the files only; shows no result")
    a = ap.parse_args(argv)
    ng = sites_ng()
    missing, absent, narrow = check()
    print(f"Planned {len(planned())} files: {len(planned()) - len(missing) - len(absent)} held, {len(absent)} marked absent, "
          f"{len(missing)} still to download, {narrow} with Gabon only (limit {MAX_GABON_ONLY}).")
    ready = not missing and narrow <= MAX_GABON_ONLY
    if a.check or not ready:
        print("Ready to score." if ready else "Not ready: nothing was scored.")
        return 0 if ready else 1
    if RESULT.exists():
        print(f"Already scored once: see {RESULT}. The protocol allows one run.")
        return 1
    ng_units = {u: f for u, f in ng.dropna(subset=["field"])[["unit", "field"]].itertuples(index=False) if f in NIGERIA}
    left_out = set(ng.dropna(subset=["field"]).unit) - set(ng_units)
    scored = {"Gabon": GABON, "Nigeria": ng_units}
    ev = pd.read_csv(EVENTS, parse_dates=["start", "end"])
    code = {f: (c, u) for c, d in scored.items() for u, f in d.items()}
    ev = ev.assign(country=[code[f][0] for f in ev.field], unit=[code[f][1] for f in ev.field])
    text = f"rule-v2 on past Nightfire nights, scored {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Private: holds alarm dates.\n\n"
    for name, k in (("rule-v2 (decides)", None), ("rule-v2-1400k (for information)", 1400)):
        det, passes = keep(*rule_v2.load(min_temp_k=k))
        runs = {"Gabon": drops_and_days(det, passes, rule_v2.sites()),
                "Nigeria": drops_and_days(load_ng(ng, min_temp_k=k), passes, ng)}
        text += report(name, score(ev, runs, scored, left_out)) + "\n"
        for country, (d, _) in runs.items():
            d = d[d.unit.isin(scored[country]) & (d.start >= SCORE_FROM)]
            text += f"{country}, all drops: " + ("; ".join(
                f"{scored[country][r.unit]} {r.start:%Y-%m-%d} to {r.end:%Y-%m-%d}" for r in d.itertuples()) or "none") + "\n"
        text += "\n"
    RESULT.write_text(text)
    print(text + f"Saved in {RESULT} (not committed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
