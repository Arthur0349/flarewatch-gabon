"""Daily run of the frozen nightly alarm (tag rule-v1): python -m flarewatch.live

1. Fetch the last few nights of VIIRS detections for the Gabon box from the FIRMS area API
   (Suomi NPP, NOAA-20, NOAA-21; needs env FIRMS_MAP_KEY).
2. Append night detections matched to oil flare sites, and the list of satellite passes, to the
   compact history in data/processed/ (committed, so the run needs no raw files).
3. Run nightly.alarms / episodes on the full history, unchanged.
4. Append NEW alarm episodes to data/alerts/alerts.csv (append-only: a logged line is never edited),
   write data/alerts/status.json (state of each field today) and data/alerts/new_alerts.md
   (body of the GitHub issue opened by the workflow when there is something new).
"""
import io
import json
import os
import sys
from datetime import datetime, timezone

import pandas as pd
import requests

from . import eog_monthly, firms, nightly
from .config import DATA, load_settings

PROC = DATA / "processed"
ALERTS = DATA / "alerts"
DET_FILE = PROC / "night_site_detections.csv.gz"
PASS_FILE = PROC / "night_passes.csv.gz"
SOURCES = ["VIIRS_SNPP_NRT", "VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT"]
SAT = {"N": "SNPP", "SNPP": "SNPP", "Suomi NPP": "SNPP", "1": "N20", "N20": "N20", "J1": "N20", "NOAA-20": "N20",
       "2": "N21", "N21": "N21", "J2": "N21", "NOAA-21": "N21"}
DET_COLS = ["acq_date", "acq_time", "satellite", "latitude", "longitude", "frp", "site_id"]


def normalise(d: pd.DataFrame) -> pd.DataFrame:
    """FIRMS rows (download tool or API) -> night rows with the columns the alarm needs."""
    d = d[d.daynight == "N"].copy()
    # an empty answer from one satellite turns columns into 'object' when concatenated: force numbers
    for c in ("latitude", "longitude", "frp"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["latitude", "longitude"])
    d["satellite"] = d.satellite.astype(str).map(SAT).fillna(d.satellite.astype(str))
    d["acq_time"] = d.acq_time.astype(str).str.zfill(4)
    d["date"] = pd.to_datetime(d.acq_date)
    d["pass_id"] = d.acq_date + "_" + d.satellite
    return d.drop_duplicates(["latitude", "longitude", "acq_date", "acq_time", "satellite"])


def split(d: pd.DataFrame):
    """Matched oil-site detections and the pass list (any detection in the box marks a pass)."""
    d = firms.match_sites(d)
    oil = set(eog_monthly.sites().site_id)
    det = d[d.site_id.isin(oil)][DET_COLS].copy()
    passes = d.groupby(["acq_date", "satellite"]).size().rename("n_detections").reset_index()
    return det, passes


def fetch(key: str, days: int = 5) -> pd.DataFrame:
    r = load_settings()["region"]
    box = f"{r['lon_min']},{r['lat_min']},{r['lon_max']},{r['lat_max']}"
    out = []
    for src in SOURCES:
        url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{src}/{box}/{days}"
        resp = requests.get(url, timeout=120)
        resp.raise_for_status()
        if not resp.text.startswith("latitude"):
            raise RuntimeError(f"FIRMS API answered for {src}: {resp.text[:200]}")
        out.append(pd.read_csv(io.StringIO(resp.text), dtype={"acq_time": str, "version": str}))
    return pd.concat(out, ignore_index=True)


def append(det_new, passes_new):
    det = pd.concat([pd.read_csv(DET_FILE, dtype={"acq_time": str}), det_new], ignore_index=True)
    det = det.drop_duplicates(["acq_date", "acq_time", "satellite", "latitude", "longitude"]).sort_values(
        ["acq_date", "acq_time", "satellite"])
    passes = pd.concat([pd.read_csv(PASS_FILE), passes_new], ignore_index=True)
    passes = passes.groupby(["acq_date", "satellite"], as_index=False).n_detections.max().sort_values(["acq_date", "satellite"])
    det.to_csv(DET_FILE, index=False)
    passes.to_csv(PASS_FILE, index=False)
    return det, passes


def load_history():
    det = pd.read_csv(DET_FILE, dtype={"acq_time": str})
    passes = pd.read_csv(PASS_FILE)
    for x in (det, passes):
        x["date"] = pd.to_datetime(x.acq_date)
        x["pass_id"] = x.acq_date + "_" + x.satellite
    return det, passes


def run_alarm(det, passes):
    cl = nightly.field_passes(det, passes)
    a = nightly.alarms(cl)
    return cl, a, nightly.episodes(a)


def status(cl, a, today: pd.Timestamp, win: int = 28) -> list:
    """State of each named field: alarm (drop/rise in the last 3 days), cloudy (too few clear passes), or normal."""
    out = []
    for unit, name in nightly.NAMES.items():
        g = cl[(cl.unit == unit) & (cl.date > today - pd.Timedelta(days=win))]
        recent = a[(a.unit == unit) & (a.date >= today - pd.Timedelta(days=3))]
        base = cl[(cl.unit == unit) & (cl.date <= today - pd.Timedelta(days=win))
                  & (cl.date > today - pd.Timedelta(days=win + 120))].detected.mean()
        if len(recent):
            state = "alarm: " + recent.kind.iloc[-1]
        elif len(g) < 4:
            state = "cloudy"
        elif not base >= 0.4:  # the drop alarm needs a baseline >= 0.4: a fainter flare cannot be judged
            state = "too faint"
        else:
            state = "normal"
        out.append({"field": name, "unit": unit, "state": state, "clear_passes_28d": int(len(g)),
                    "seen_28d": int(g.detected.sum())})
    return out


def log_new(eps: pd.DataFrame, run_day: str, rule: str = "rule-v1") -> pd.DataFrame:
    """Append episodes not yet in the log. Key = (unit, kind, episode start)."""
    f = ALERTS / "alerts.csv"
    cols = ["logged_on", "rule", "commit", "field", "unit", "kind", "first_alarm", "last_alarm"]
    log = pd.read_csv(f) if f.exists() else pd.DataFrame(columns=cols)
    seen = set(zip(log.unit, log.kind, log.first_alarm.astype(str)))
    eps = eps.assign(first=eps.start.dt.strftime("%Y-%m-%d"), last=eps.end.dt.strftime("%Y-%m-%d"))
    new = eps[[(u, k, s) not in seen for u, k, s in zip(eps.unit, eps.kind, eps["first"])]]
    rows = pd.DataFrame({"logged_on": run_day, "rule": rule, "commit": os.environ.get("GITHUB_SHA", "local")[:7],
                         "field": new.field.fillna(new.unit), "unit": new.unit, "kind": new.kind,
                         "first_alarm": new["first"], "last_alarm": new["last"]})
    pd.concat([log, rows], ignore_index=True).to_csv(f, index=False)
    return rows


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    run_day = datetime.now(timezone.utc).date().isoformat()
    if "--no-fetch" not in argv:
        key = os.environ.get("FIRMS_MAP_KEY")
        if not key:
            raise SystemExit("Set FIRMS_MAP_KEY (FIRMS area API key)")
        det_new, passes_new = split(normalise(fetch(key)))
        append(det_new, passes_new)
        print(f"Fetched {len(det_new)} oil-site detections over {len(passes_new)} passes")
    det, passes = load_history()
    cl, a, eps = run_alarm(det, passes)
    first_run = not (ALERTS / "alerts.csv").exists()
    # the first run back-fills history: those lines are marked 'backfill', never claimed as real-time calls
    new = log_new(eps, "backfill" if first_run else run_day)
    today = pd.Timestamp(det.date.max())
    st = status(cl, a, today)
    (ALERTS / "status.json").write_text(json.dumps({"run": run_day, "data_until": today.date().isoformat(),
                                                    "rule": "rule-v1", "fields": st}, indent=1))
    recent_new = new[pd.to_datetime(new.first_alarm) >= today - pd.Timedelta(days=30)] if not first_run else new.iloc[0:0]
    md = ALERTS / "new_alerts.md"
    if len(recent_new):
        lines = [f"Flarewatch rule-v1, run {run_day} (FIRMS data to {today.date()}):", ""]
        lines += [f"- **{r.field}**: {r.kind} alarm since {r.first_alarm}" for r in recent_new.itertuples()]
        lines += ["", "Logged in data/alerts/alerts.csv. Check against operator news before treating as an outage."]
        md.write_text("\n".join(lines) + "\n")
    elif md.exists():
        md.unlink()
    print(f"{len(new)} new episodes logged ({len(recent_new)} recent). Status:")
    for s in st:
        print(f"  {s['field']:8s} {s['state']:12s} seen {s['seen_28d']}/{s['clear_passes_28d']} clear passes (28 d)")


if __name__ == "__main__":
    main()
