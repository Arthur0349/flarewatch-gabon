"""NRT vs archive (standard processing) parity: python analysis/parity_check.py [--start YYYY-MM-DD --end YYYY-MM-DD]

rule-v1 was validated on FIRMS archive (SP) data; the daily run feeds it near-real-time (NRT) data.
Once the archive covers a period the daily run already saw, this script re-downloads that period as SP
(FIRMS area API, needs FIRMS_MAP_KEY), runs the alarm on both versions of the history and compares:
  - satellite passes in both versions or only one (outer join),
  - clear (pass, field) rows: same detection, different detection, or present in one version only,
  - detection rate on clear passes per field,
  - alarm episodes inside the window.
Writes data/alerts/parity.json. Default window: 150 to 90 days ago (SP usually lags NRT by 2-3 months).
"""
import argparse
import io
import json
import os
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

from flarewatch import live, nightly, parity
from flarewatch.config import DATA, load_settings

SP_SOURCES = ["VIIRS_SNPP_SP", "VIIRS_NOAA20_SP", "VIIRS_NOAA21_SP"]


def fetch_sp(key, start, end):
    r = load_settings()["region"]
    box = f"{r['lon_min']},{r['lat_min']},{r['lon_max']},{r['lat_max']}"
    out, day = [], pd.Timestamp(start)
    while day <= pd.Timestamp(end):
        n = min(10, (pd.Timestamp(end) - day).days + 1)
        for src in SP_SOURCES:
            url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{src}/{box}/{n}/{day:%Y-%m-%d}"
            resp = requests.get(url, timeout=120)
            if resp.ok and resp.text.startswith("latitude"):
                out.append(pd.read_csv(io.StringIO(resp.text), dtype={"acq_time": str, "version": str}))
        day += pd.Timedelta(days=n)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def summary(det, passes, start, end):
    cl, a, eps = live.run_alarm(det, passes)
    w = cl[(cl.date >= start) & (cl.date <= end)]
    rate = w.groupby("unit").detected.agg(["mean", "size"])
    e = eps[(eps.end >= start) & (eps.start <= end)]
    return w, rate, set(zip(e.unit, e.kind, e.start.dt.strftime("%Y-%m-%d")))


def main():
    today = datetime.now(timezone.utc).date()
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default=str(today - timedelta(days=150)))
    ap.add_argument("--end", default=str(today - timedelta(days=90)))
    args = ap.parse_args()
    start, end = pd.Timestamp(args.start), pd.Timestamp(args.end)

    det, passes = live.load_history()
    sp = fetch_sp(os.environ["FIRMS_MAP_KEY"], start, end)
    res = {"checked_on": str(today), "window": [args.start, args.end]}
    if sp.empty:
        res["status"] = "archive not yet available for this window"
    else:
        det_sp, passes_sp = live.split(live.normalise(sp))
        for x in (det_sp, passes_sp):
            x["date"] = pd.to_datetime(x.acq_date)
            x["pass_id"] = x.acq_date + "_" + x.satellite
        inside = (det.date >= start) & (det.date <= end)
        det_alt = pd.concat([det[~inside], det_sp], ignore_index=True)
        pin = (passes.date >= start) & (passes.date <= end)
        passes_alt = pd.concat([passes[~pin], passes_sp], ignore_index=True)
        w_nrt, r_nrt, e_nrt = summary(det, passes, start, end)
        w_sp, r_sp, e_sp = summary(det_alt, passes_alt, start, end)
        named = [u for u in nightly.NAMES if u in r_nrt.index or u in r_sp.index]
        win_nrt = passes[(passes.date >= start) & (passes.date <= end)]
        fp = parity.compare_field_passes(w_nrt, w_sp)
        res.update({
            "status": "ok",
            "passes": parity.compare_passes(win_nrt, passes_sp),
            "field_passes": fp,
            "field_pass_agreement": fp["agreement_all"],  # one-sided rows count as disagreements
            "detection_rate": {nightly.NAMES[u]: {"nrt": round(float(r_nrt["mean"].get(u, float("nan"))), 3),
                                                  "sp": round(float(r_sp["mean"].get(u, float("nan"))), 3)} for u in named},
            "episodes_nrt_only": sorted(map(list, e_nrt - e_sp)),
            "episodes_sp_only": sorted(map(list, e_sp - e_nrt)),
        })
    (DATA / "alerts" / "parity.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
