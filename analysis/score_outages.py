"""Score the monthly outage alarms against disclosed events: PYTHONPATH=src python analysis/score_outages.py

Truth: data/reference/outage_truth.csv (operator disclosures, built BEFORE scoring).
Baseline: the same events moved to random dates (2,000 draws). If the real score is not clearly
above the random one, the alarm is not an indicator.
"""
import pandas as pd

from flarewatch import outages
from flarewatch.config import DATA

K, N, s = outages.site_matrices()
KU, NU = outages.field_matrices(K, N, s)
a = outages.alarms(KU, NU)

truth = pd.read_csv(DATA / "reference" / "outage_truth.csv", parse_dates=["start", "end"])
truth = truth[truth.end <= "2024-05-31"]  # EOG monthly data ends May 2024
P = pd.Period
active = {"Etame": (P("2013-04", "M"), P("2024-05", "M")), "Dussafu": (P("2018-09", "M"), P("2024-05", "M")),
          "Ezanga": (P("2013-04", "M"), P("2024-05", "M"))}

r = outages.score(truth, a)
rnd = outages.permutation(truth, a, active)
print(f"All Gabon: {len(a)} alarm-months ({(a.kind == 'drop').sum()} drop, {(a.kind == 'rise').sum()} rise) over {KU.shape[1]} fields")
print(f"Events caught: {r['caught']} of {r['events']}  (random dates: {rnd.caught.mean():.1f}; "
      f"p = {(rnd.caught >= r['caught']).mean():.2f})")
print(f"Alarm episodes matching an event: {r['true_episodes']} of {r['episodes']}  "
      f"(random: {(rnd.true_episodes / rnd.episodes).mean():.0%})")
pd.set_option("display.width", 200)
print(a[a.field.isin(active)].round({'base': 2, 'expected': 2}).to_string(index=False))
