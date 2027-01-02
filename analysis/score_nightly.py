"""Score the nightly FIRMS alarm against disclosed events: PYTHONPATH=src python analysis/score_nightly.py [--quick]

Runs from the committed history (data/processed/night_*.csv.gz), so no raw download is needed.
Compares rule-v1 with three null models (src/flarewatch/nulls.py): uniform random dates (the original v3
test), same time of year, and dates with a similar number of clear passes. Each is run on three event lists:
the v3 list (built before the alarm review), the reviewed list, and the reviewed list without the one event
found after seeing its alarm (Hibiscus / Ruche, `found_via = after_alarm`).

As published in Dec 2026: the unit called Etame here is M'Bya, so its score does not stand
(docs/CORRECTION_ETAME.md; corrected score: analysis/etame_correction.py).
"""
import sys

import pandas as pd

from flarewatch import live, nightly, nulls
from flarewatch.config import DATA

N = 300 if "--quick" in sys.argv else 2000
det, passes = live.load_history()
det = det[det.site_id > 0]
passes = passes[["pass_id", "date", "satellite"]].drop_duplicates("pass_id")
cl, a, eps = live.run_alarm(det, passes)

truth = pd.read_csv(DATA / "reference" / "outage_truth.csv", parse_dates=["start", "end"])
active = {"Etame": ("2013-01-01", "2026-11-30"), "Dussafu": ("2018-10-01", "2026-11-30"),
          "Ezanga": ("2013-01-01", "2026-11-30")}
lists = {
    "v3 list (before review)": truth[truth.found_via == "disclosure_search"],
    "reviewed list": truth,
    "reviewed, without after-alarm": truth[truth.found_via != "after_alarm"],
}
print(f"FIRMS night detections {det.date.min():%Y-%m-%d} to {det.date.max():%Y-%m-%d}, {N} random draws per null")
rows = []
for name, t in lists.items():
    h, n, good, ne, caught = nightly.score(t, eps)
    for how in ("uniform", "season", "clear"):
        r = nulls.matched_permutation(t, eps, active, how=how, cl=cl, n=N)
        rows.append({"events": name, "null": how, "caught": f"{h} of {n}", "chance": round(r.caught.mean(), 2),
                     "p": round((r.caught >= h).mean(), 4), "precision": f"{good}/{ne} ({good / max(ne, 1):.0%})",
                     "chance precision": f"{r.precision.mean():.0%}"})
pd.set_option("display.width", 200)
print("AS PUBLISHED: 'Etame' is M'Bya, see docs/CORRECTION_ETAME.md; corrected score: analysis/etame_correction.py")
print(pd.DataFrame(rows).to_string(index=False))
print("p is not corrected for the 4 window/threshold settings tried (multiply by 4 for a Bonferroni bound).")
for f, start, alarm in nightly.score(truth, eps)[4]:
    print(f"  caught {f} event of {start}: first alarm {alarm}")
day = truth[truth.date_confidence.isin(["exact", "approx"]) & (truth.kind != "partial")]
h2, n2, _, _, _ = nightly.score(day, eps)
r2 = nulls.matched_permutation(day, eps, active, how="season", n=N)
print(f"Day-dated events only: {h2} of {n2} (same-season chance: {r2.caught.mean():.1f}; p = {(r2.caught >= h2).mean():.3f})")
print(f"Alarm episodes per year, all {cl.unit.nunique()} units: {len(eps) / 14.9:.1f}; "
      f"on the 3 scored fields: {eps.field.isin(active).sum() / 14.9:.1f}")
print(eps[eps.field.isin(active)].to_string(index=False))
