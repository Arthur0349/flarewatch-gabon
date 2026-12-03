"""Score the nightly FIRMS alarm against disclosed events: PYTHONPATH=src python analysis/score_nightly.py

Needs the FIRMS CSVs in data/raw/firms/, including the 2012+ history downloaded with the
custom box 7.5,-4.5,14.6,2.4 (a 'Country = Gabon' download drops all offshore detections).
"""
import pandas as pd

from flarewatch import firms, nightly
from flarewatch.config import DATA

d = firms.match_sites(firms.load_night())
det = d[d.site_id > 0]
passes = d[["pass_id", "date", "satellite"]].drop_duplicates("pass_id")
cl = nightly.field_passes(det, passes)
eps = nightly.episodes(nightly.alarms(cl))

truth = pd.read_csv(DATA / "reference" / "outage_truth.csv", parse_dates=["start", "end"])
active = {"Etame": ("2013-01-01", "2026-11-30"), "Dussafu": ("2018-10-01", "2026-11-30"),
          "Ezanga": ("2013-01-01", "2026-11-30")}
h, n, good, ne, caught = nightly.score(truth, eps)
rnd = nightly.permutation(truth, eps, active)
print(f"FIRMS night detections {d.date.min():%Y-%m-%d} to {d.date.max():%Y-%m-%d}")
print(f"Events caught: {h} of {n} (random dates: {rnd.caught.mean():.1f}; p = {(rnd.caught >= h).mean():.3f})")
print(f"Alarm episodes matching an event: {good} of {ne} ({good / max(ne, 1):.0%}; random: {rnd.precision.mean():.0%})")
for f, start, alarm in caught:
    print(f"  caught {f} event of {start}: first alarm {alarm}")
# Robustness: only events dated to the day (date_confidence exact/approx). Wide month/quarter windows are
# already fair (random dates keep the same durations), but this shows how much rests on them.
day = truth[truth.date_confidence.isin(["exact", "approx"]) & (truth.kind != "partial")]
h2, n2, _, _, _ = nightly.score(day, eps)
rnd2 = nightly.permutation(day, eps, active)
print(f"Day-dated events only: {h2} of {n2} (random: {rnd2.caught.mean():.1f}; p = {(rnd2.caught >= h2).mean():.3f})")
print(f"Alarm episodes per year, all {cl.unit.nunique()} fields: {len(eps) / 14.9:.1f}")
pd.set_option("display.width", 200)
print(eps[eps.field.isin(active)].to_string(index=False))
