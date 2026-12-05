"""rule-v2: the rule-v1 alarm, unchanged, run on VIIRS Nightfire instead of FIRMS (shadow test).

    python -m flarewatch.rule_v2          # after each download session (tools/vnf_session.py)

What changes from rule-v1, and only this (fixed on 5 Dec 2026, before any rule-v2 alarm existed; amendment 2
of docs/PREREGISTRATION.md):
  data     Nightfire v40 nightly files in data/raw/vnf/ (NOAA-20 and NOAA-21), one file = one pass.
           A detection counts for a site if it falls within vnf.match_km of it, in Gabon (flarewatch.area),
           whatever its temperature: rule-v1 counts every FIRMS detection on a site the same way.
  sites    the catalog Nightfire uses: EOG 2012-24 sites plus extra_sites.csv, without the complexes marked
           'exclude' in site_checks.csv (the SOGARA refinery). Units are complexes, Etame's former FPSO merged
           with Etame, as in rule-v1.
What does not change: the clear-pass proxy (nightly.field_passes logic, copied below because nightly.py is
frozen to the EOG catalog), nightly.alarms and nightly.episodes with rule-v1's own parameters (28-day window,
120-day baseline, alpha 0.005, baseline >= 0.4 for drops, <= 0.08 for rises). No parameter was tuned on
Nightfire data: none could be, since only 51 nights existed when it was frozen.

Licence (EOG 1b, 1f): the alarm log is built from nightly VNF data and is kept in data/raw/vnf/ (not committed)
until EOG agrees that alarm dates may be published. What is committed is a timestamp of each new episode
without its content: data/alerts/rule_v2_commitments.csv holds a SHA-256 of a random salt plus the episode.
Publishing the salt later proves the episode was logged on that date, and nothing can be read from the hash.
"""
import csv
import hashlib
import json
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import firms, nightly, vnf
from .config import DATA

RULE = "rule-v2"
FROZEN_ON = "2026-12-05"
# Secondary variant declared in amendment 3 (5 Dec 2026, before any alarm): same rule, counting only
# detections at or above 1,400 K. Reported beside rule-v2, never instead of it.
VARIANTS = {"rule-v2": None, "rule-v2-1400k": 1400}
PARAMS = {"ref_km": 250, "act_days": 60, "vis_min": 0.25,                                   # clear-pass proxy
          "win": 28, "base_days": 120, "alpha": 0.005, "p_on": 0.4, "p_off": 0.08, "nmin": 4,  # nightly.alarms
          "maxgap": 7}                                                                        # nightly.episodes
RAW = DATA / "raw" / "vnf"
LOCAL_LOG = RAW / "rule_v2_alerts.csv"            # not committed (licence): unit, kind, dates, salt
COMMITS = DATA / "alerts" / "rule_v2_commitments.csv"
STATUS = RAW / "rule_v2_status.json"
COVERAGE = DATA / "alerts" / "rule_v2_coverage.csv"  # committed: counts of nights only, no VNF content


def sites() -> pd.DataFrame:
    s = vnf.all_sites()
    s = s[s.category == "oil"].copy()
    s["unit"] = s.complex.astype(str).replace(nightly.MERGE)
    return s.reset_index(drop=True)


def load(raw_dir=None, min_temp_k=None):
    """Detections on oil sites (site_id, pass_id, date) and the pass list, from the VNF files present.

    min_temp_k: None for rule-v2 (every detection counts, as in rule-v1); 1400 for the declared variant.
    """
    raw_dir = Path(raw_dir) if raw_dir else RAW
    files = sorted(p for p in raw_dir.glob("VNF_*") if vnf.NAME.search(p.name))
    if not files:
        raise FileNotFoundError(f"No VNF files in {raw_dir}")
    meta = pd.DataFrame([vnf.parse_name(f) for f in files]).drop_duplicates(["night", "satellite"])
    passes = meta.rename(columns={"night": "date"})[["date", "satellite"]]
    passes["pass_id"] = passes.date.dt.strftime("%Y-%m-%d") + "_" + passes.satellite
    m = vnf.match(vnf.load(raw_dir))
    m = m[(m.category == "oil") & m.in_gabon & m.site_id.isin(sites().site_id)]
    if min_temp_k is not None:
        m = m[m.temp_k >= min_temp_k]
    det = m.assign(date=m.night, pass_id=m.night.dt.strftime("%Y-%m-%d") + "_" + m.satellite)
    return det[["site_id", "pass_id", "date"]].drop_duplicates(), passes.reset_index(drop=True)


def field_passes(det, passes, s=None, ref_km=250, act_days=60, vis_min=0.25):
    """nightly.field_passes on another site table (same logic, line for line)."""
    s = sites() if s is None else s
    units = sorted(s.unit.unique())
    passes = passes.sort_values(["date", "satellite"]).reset_index(drop=True)
    pidx = {p: i for i, p in enumerate(passes.pass_id)}
    ids = s.site_id.to_numpy(int)
    sidx = {v: i for i, v in enumerate(ids)}
    D = np.zeros((len(passes), len(ids)), bool)
    dd = det[det.site_id.isin(sidx) & det.pass_id.isin(pidx)]
    D[dd.pass_id.map(pidx).values, dd.site_id.map(sidx).values] = True
    U = np.zeros((len(passes), len(units)), bool)
    for j, u in enumerate(units):
        U[:, j] = D[:, (s.unit == u).to_numpy()].any(axis=1)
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


def run(det, passes, s=None):
    p = PARAMS
    cl = field_passes(det, passes, s, p["ref_km"], p["act_days"], p["vis_min"])
    if cl.empty:
        return cl, pd.DataFrame(columns=["unit", "date", "kind", "base", "k", "n", "field"]), \
            pd.DataFrame(columns=["unit", "kind", "start", "end", "field"])
    a = nightly.alarms(cl, p["win"], p["base_days"], p["alpha"], p["p_on"], p["p_off"], p["nmin"])
    return cl, a, nightly.episodes(a, p["maxgap"])


def status(cl, a, today, win=28) -> list:
    """Like rule-v1's status, plus 'warming up' while the 120-day baseline has under 20 clear passes."""
    out = []
    for unit, name in nightly.NAMES.items():
        g = cl[(cl.unit == unit) & (cl.date > today - pd.Timedelta(days=win))]
        b = cl[(cl.unit == unit) & (cl.date <= today - pd.Timedelta(days=win))
               & (cl.date > today - pd.Timedelta(days=win + PARAMS["base_days"]))]
        recent = a[(a.unit == unit) & (a.date >= today - pd.Timedelta(days=3))]
        if len(recent):
            state = "alarm: " + recent.kind.iloc[-1]
        elif len(b) < 20:
            state = "warming up"
        elif len(g) < PARAMS["nmin"]:
            state = "cloudy"
        elif not b.detected.mean() >= PARAMS["p_on"]:
            state = "too faint"
        else:
            state = "normal"
        out.append({"field": name, "unit": unit, "state": state, "clear_passes_28d": int(len(g)),
                    "seen_28d": int(g.detected.sum()), "baseline_clear_passes": int(len(b))})
    return out


def digest(salt: str, unit: str, kind: str, first_alarm: str, rule: str = RULE) -> str:
    return hashlib.sha256(f"{salt}|{rule}|{unit}|{kind}|{first_alarm}".encode()).hexdigest()


def coverage(passes: pd.DataFrame) -> pd.DataFrame:
    """Nights downloaded per month and satellite: public, so gaps in the manual collection are visible."""
    c = passes.assign(month=passes.date.dt.strftime("%Y-%m")).groupby(["month", "satellite"]).size()
    c = c.rename("nights").reset_index()
    days = pd.to_datetime(c.month + "-01").dt.days_in_month
    return c.assign(days_in_month=days.values)


def log_new(eps, run_day: str, local=LOCAL_LOG, commits=COMMITS, rule: str = RULE) -> int:
    """Append new episodes (key: unit, kind, first alarm) to the local log and their hashes to the public file."""
    eps = eps[pd.to_datetime(eps.start) >= pd.Timestamp(FROZEN_ON)]  # only prospective episodes are logged
    seen = set()
    if Path(local).exists():
        with open(local, newline="") as f:
            seen = {(r["rule"], r["unit"], r["kind"], r["first_alarm"]) for r in csv.DictReader(f)}
    new = [(r.unit, r.kind, r.start.strftime("%Y-%m-%d"), r.end.strftime("%Y-%m-%d")) for r in eps.itertuples()
           if (rule, r.unit, r.kind, r.start.strftime("%Y-%m-%d")) not in seen]
    if not new:
        return 0
    for path, header in ((local, ["logged_on", "rule", "unit", "field", "kind", "first_alarm", "last_alarm", "salt", "sha256"]),
                         (commits, ["logged_on", "rule", "sha256"])):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        if not Path(path).exists():
            with open(path, "w", newline="") as f:
                csv.writer(f).writerow(header)
    with open(local, "a", newline="") as fl, open(commits, "a", newline="") as fc:
        for unit, kind, first, last in new:
            salt = secrets.token_hex(16)
            h = digest(salt, unit, kind, first, rule)
            csv.writer(fl).writerow([run_day, rule, unit, nightly.NAMES.get(unit, unit), kind, first, last, salt, h])
            csv.writer(fc).writerow([run_day, rule, h])
    return len(new)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    run_day = datetime.now(timezone.utc).date().isoformat()
    det, passes = load()
    cl, a, eps = run(det, passes)
    n = log_new(eps, run_day)
    det_k, _ = load(min_temp_k=VARIANTS["rule-v2-1400k"])
    n_k = log_new(run(det_k, passes)[2], run_day, rule="rule-v2-1400k")
    COVERAGE.parent.mkdir(parents=True, exist_ok=True)
    coverage(passes).to_csv(COVERAGE, index=False)
    today = pd.Timestamp(passes.date.max())
    st = status(cl, a, today)
    STATUS.write_text(json.dumps({"run": run_day, "data_until": today.date().isoformat(), "rule": RULE,
                                  "passes": int(len(passes)), "fields": st}, indent=1))
    print(f"{RULE}: {len(passes)} Nightfire passes, data to {today.date()}. {n} new episode(s) logged "
          f"(+{n_k} for the 1,400 K variant).")
    for x in st:
        print(f"  {x['field']:8s} {x['state']:12s} seen {x['seen_28d']}/{x['clear_passes_28d']} clear passes (28 d), "
              f"baseline {x['baseline_clear_passes']} clear passes")
    print(f"Coverage written to {COVERAGE.relative_to(DATA.parent)}: commit it after each session.")
    if n or n_k:
        print(f"New episodes are in {LOCAL_LOG.relative_to(DATA.parent)} (local only). Commit "
              f"{COMMITS.relative_to(DATA.parent)}: it timestamps them without revealing them.")


if __name__ == "__main__":
    main()
