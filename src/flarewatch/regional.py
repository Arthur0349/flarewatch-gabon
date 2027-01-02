"""West Africa reference tables, and the daily FIRMS watch on the eight Nigerian fields of the live trial.

    python -m flarewatch.regional            # daily (GitHub Action), after rule-v1; needs FIRMS_MAP_KEY

The watch is display only: it raises no alarm and no rule reads it. It asks one thing per satellite pass: was the
flare seen on a pass where enough neighbouring flares were seen (rule-v1's clear-pass proxy, in rule_v2.field_passes)?
History to 31 Dec 2026 is a FIRMS archive download (data/processed/nigeria_detections.csv.gz, never rewritten). Newer
nights are appended to nigeria_recent.csv, a plain text file so that daily commits stay small in git.
"""
import io
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests
from sklearn.neighbors import BallTree

from . import live, rule_v2
from .config import DATA

REF, TRUTH, PROC, ALERTS = DATA / "reference", DATA / "truth", DATA / "processed", DATA / "alerts"
HISTORY, RECENT, STATUS = PROC / "nigeria_detections.csv.gz", PROC / "nigeria_recent.csv", ALERTS / "nigeria_status.json"
BOX = {"lat": (3.0, 6.0), "lon": (4.0, 8.6)}
MATCH_KM, UNIT_KM, WIN = 1.0, 8.0, 28
MAX_DAYS, API_DAYS = 60, 5                       # nights fetched at most in one run, nights per API call
COLS = ["acq_date", "satellite", "site_id"]


# ---------------------------------------------------------------- tables
def flares() -> pd.DataFrame:
    return pd.read_csv(REF / "west_africa_flares.csv", keep_default_na=False, na_values={"catalog_heat_mw": [""]})


def volumes() -> pd.DataFrame:
    """flare_id, year, bcm (World Bank, CC BY 4.0). A flare without a World Bank point within 1 km has no row."""
    w = pd.read_csv(REF / "west_africa_volumes.csv")
    return w.melt("flare_id", var_name="year", value_name="bcm").astype({"year": int}).dropna()


def countries() -> pd.DataFrame:
    return pd.read_csv(REF / "country_flaring.csv")


def live_fields() -> pd.DataFrame:
    return pd.read_csv(REF / "live_fields.csv")


def stops() -> pd.DataFrame:
    return pd.read_csv(REF / "field_stops.csv", parse_dates=["start", "end"], keep_default_na=True)


def output() -> pd.DataFrame:
    """Nigerian official output by field and month, with 'usual': the median of the six months before, where there are at least three."""
    o = pd.read_csv(TRUTH / "nigeria_output.csv")
    o["date"] = pd.to_datetime(o.month)
    o = o.sort_values(["field", "date"])
    o["usual"] = o.groupby("field").kbd.transform(lambda s: s.shift(1).rolling(6, min_periods=3).median())
    o["share"] = (o.kbd / o.usual).where(o.usual > 1)
    return o.reset_index(drop=True)


# ---------------------------------------------------------------- the Nigerian watch
def sites() -> pd.DataFrame:
    """Nigerian-box flares as rule_v2.field_passes wants them. Flares under 8 km apart are one unit; trial fields stand alone."""
    f = flares()
    f = f[(f.level != "platform") & f.lat.between(*BOX["lat"]) & f.lon.between(*BOX["lon"])].reset_index(drop=True)
    xy = np.radians(f[["lat", "lon"]])
    near = BallTree(xy, metric="haversine").query_radius(xy, UNIT_KM / 6371)
    unit = np.arange(len(f))
    for i, js in enumerate(near):
        for j in js:
            a, b = unit[i], unit[j]
            unit[unit == max(a, b)] = min(a, b)
    named = live_fields().query("country == 'Nigeria'").set_index("flare_id").field
    s = pd.DataFrame({"site_id": f.flare_id, "lat": f.lat, "lon": f.lon, "unit": [f"U{u:03d}" for u in unit]})
    s["unit"] = s.site_id.map(named).fillna(s.unit)
    return s


def detections(d: pd.DataFrame, s: pd.DataFrame | None = None) -> pd.DataFrame:
    """Normalised FIRMS night rows -> one row per pass and flare seen, plus site_id 0 once per pass (the pass took place)."""
    s = sites() if s is None else s
    passes = d[["acq_date", "satellite"]].drop_duplicates().assign(site_id=0)
    if len(d):
        dist, i = BallTree(np.radians(s[["lat", "lon"]]), metric="haversine").query(np.radians(d[["latitude", "longitude"]]), k=1)
        d = d.assign(site_id=s.site_id.to_numpy()[i[:, 0]])[dist[:, 0] * 6371 <= MATCH_KM]
    return pd.concat([d[COLS], passes[COLS]]).drop_duplicates().sort_values(COLS).reset_index(drop=True)


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(detections, passes) in the shape rule_v2.field_passes expects."""
    d = pd.concat([pd.read_csv(f) for f in (HISTORY, RECENT) if f.exists()], ignore_index=True).drop_duplicates()
    d["date"] = pd.to_datetime(d.acq_date)
    d["pass_id"] = d.acq_date + "_" + d.satellite
    p = d[["date", "satellite", "pass_id"]].drop_duplicates("pass_id").reset_index(drop=True)
    return d.loc[d.site_id > 0, ["site_id", "pass_id", "date"]], p


def clear_passes() -> pd.DataFrame:
    """One row per clear pass and trial field: date, satellite, unit (the field's name), detected."""
    det, passes = load()
    cl = rule_v2.field_passes(det, passes, sites())
    return cl[cl.unit.isin(live_fields().field)].reset_index(drop=True)


def status(cl: pd.DataFrame, today: pd.Timestamp) -> list:
    """28-day state of each field, in the words of rule-v1's board, without alarms."""
    out = []
    for field in live_fields().query("country == 'Nigeria'").field:
        g = cl[cl.unit == field]
        now = g[(g.date > today - pd.Timedelta(days=WIN)) & (g.date <= today)]
        base = g[(g.date <= today - pd.Timedelta(days=WIN)) & (g.date > today - pd.Timedelta(days=WIN + 120))]
        usual = float(base.detected.mean()) if len(base) >= 20 else None
        state = "cloudy" if len(now) < 4 else "too faint" if usual is None or usual < 0.4 else "normal"
        out.append({"field": field, "unit": field, "state": state, "clear_passes_28d": int(len(now)),
                    "seen_28d": int(now.detected.sum()), "usual_share": None if usual is None else round(usual, 3)})
    return out


def write_status(run_day: str) -> dict:
    cl = clear_passes()
    _, passes = load()
    today = passes.date.max()
    st = {"run": run_day, "data_until": today.date().isoformat(), "rule": "display only, no alarm", "fields": status(cl, today)}
    STATUS.write_text(json.dumps(st, indent=1))
    return st


def fetch(key: str, since: date, today: date) -> pd.DataFrame:
    """FIRMS near-real-time nights from `since` to today, in calls of five days."""
    box = f"{BOX['lon'][0]},{BOX['lat'][0]},{BOX['lon'][1]},{BOX['lat'][1]}"
    since, out = max(since, today - timedelta(days=MAX_DAYS)), []
    while since <= today:
        for src in live.SOURCES:
            r = requests.get(f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{src}/{box}/{API_DAYS}/{since}", timeout=120)
            if r.status_code != 200 or not r.text.startswith("latitude"):   # never print the address: it holds the key
                raise RuntimeError(f"FIRMS API, {src} from {since}: status {r.status_code}")
            out.append(pd.read_csv(io.StringIO(r.text), dtype={"acq_time": str, "version": str}))
        since += timedelta(days=API_DAYS)
    return live.normalise(pd.concat(out, ignore_index=True))


def main() -> int:
    key = os.environ.get("FIRMS_MAP_KEY")
    if not key:
        raise SystemExit("Set FIRMS_MAP_KEY (FIRMS area API key)")
    now = datetime.now(timezone.utc).date()
    last = load()[1].date.max().date()
    new = detections(fetch(key, last - timedelta(days=3), now))       # three nights again: late files
    old = pd.read_csv(RECENT) if RECENT.exists() else pd.DataFrame(columns=COLS)
    pd.concat([old, new]).drop_duplicates().sort_values(COLS).to_csv(RECENT, index=False)
    st = write_status(now.isoformat())
    print(f"Nigeria watch: data to {st['data_until']}")
    for f in st["fields"]:
        print(f"  {f['field']:8s} {f['state']:10s} seen {f['seen_28d']}/{f['clear_passes_28d']} clear passes (28 d)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
