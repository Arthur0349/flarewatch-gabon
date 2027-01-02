"""Effect of the Etame site correction (docs/CORRECTION_ETAME.md): PYTHONPATH=src python analysis/etame_correction.py

Complex C01 is M'Bya (Perenco), not Etame (Vaalco). Three readings of the same frozen alarms:
  as published   C01 (with C25 merged in) scored as Etame
  corrected      C25 scored as Etame, C01 set apart as M'Bya
  Dussafu and Ezanga only, frozen code untouched (the score to use from now on)
Nothing here changes rule-v1: the module settings are swapped in memory, for this script only.
"""
import pandas as pd

from flarewatch import live, nightly, nulls, outages
from flarewatch.config import DATA

N = 2000
ALL, CHECKED = ("Etame", "Dussafu", "Ezanga"), ("Dussafu", "Ezanga")
ACTIVE = {"Etame": ("2013-01-01", "2026-11-30"), "Dussafu": ("2018-10-01", "2026-11-30"), "Ezanga": ("2013-01-01", "2026-11-30")}
FIXED = {"C01": "M'Bya", "C25": "Etame"}
truth = pd.read_csv(DATA / "reference" / "outage_truth.csv", parse_dates=["start", "end"])
LISTS = {"v3 list": truth[truth.found_via == "disclosure_search"], "reviewed": truth,
         "reviewed, without after-alarm": truth[truth.found_via != "after_alarm"]}

det, passes = live.load_history()
det = det[det.site_id > 0]
passes = passes[["pass_id", "date", "satellite"]].drop_duplicates("pass_id")
published = (dict(nightly.MERGE), dict(nightly.NAMES))
rows = []


def nightly_scores(tag, fields):
    cl, _, eps = live.run_alarm(det, passes)
    for name, t in LISTS.items():
        t = t[t.field.isin(fields)]
        hit, n, good, ne, _ = nightly.score(t, eps, fields=fields)
        r = nulls.matched_permutation(t, eps, ACTIVE, how="season", cl=cl, n=N, fields=fields)
        rows.append({"reading": tag, "events": name, "caught": f"{hit} of {n}", "alarms right": f"{good} of {ne}",
                     "chance, same season": round(r.caught.mean(), 2), "p": round((r.caught >= hit).mean(), 3)})
    return cl


nightly_scores("as published", ALL)
nightly_scores("Dussafu and Ezanga", CHECKED)
nightly.MERGE, nightly.NAMES = {}, {**published[1], **FIXED}
cl = nightly_scores("corrected", ALL)
nightly.MERGE, nightly.NAMES = published
pd.set_option("display.width", 200)
print("Nightly alarm (rule-v1 on FIRMS)\n" + pd.DataFrame(rows).to_string(index=False))
for u, name in FIXED.items():
    g = cl[cl.unit == u]
    print(f"{name} ({u}): seen on {g.detected.mean():.1%} of {len(g)} clear passes, 2012-2026")

print("\nMonthly version (EOG data to May 2024)")
t24 = truth[truth.end <= "2024-05-31"]
P = pd.Period
act = {"Etame": (P("2013-04", "M"), P("2024-05", "M")), "Dussafu": (P("2018-09", "M"), P("2024-05", "M")),
       "Ezanga": (P("2013-04", "M"), P("2024-05", "M"))}
published_m = (dict(outages.MERGE), dict(outages.NAMES))
for tag, (merge, names) in {"as published": published_m, "corrected": ({}, {**published_m[1], **FIXED})}.items():
    outages.MERGE, outages.NAMES = merge, names
    a = outages.alarms(*outages.field_matrices(*outages.site_matrices()))
    for name, t in {"v3 list": t24[t24.found_via == "disclosure_search"], "reviewed": t24}.items():
        r, rnd = outages.score(t, a), outages.permutation(t, a, act)
        print(f"  {tag:13s} {name:9s} caught {r['caught']} of {r['events']}, chance {rnd.caught.mean():.1f}, "
              f"p = {(rnd.caught >= r['caught']).mean():.3f}")
outages.MERGE, outages.NAMES = published_m
