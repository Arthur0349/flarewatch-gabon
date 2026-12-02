"""Look for the 2025-26 onshore start-ups in FIRMS: PYTHONPATH=src python analysis/startups.py

Needs the raw FIRMS CSVs in data/raw/firms/. For each start-up below it prints
  1. new persistent hot spots that first appeared around the start-up date, and
  2. the known flare sites that got busiest after that date.
Copy the output into the chat / RESULTS notes; check any candidate on Sentinel-2.
"""
import pandas as pd

from flarewatch import firms, startups

# Public first-oil dates (see docs/RESULTS_v2.md for sources)
STARTUPS = {
    "Autour (KOREG), first oil 27 Nov 2025": "2025-11-27",
    "Grand N'Gongui (Assala / GOC), first oil reported 16 Apr 2026": "2026-04-16",
}

pd.set_option("display.width", 200)
d = firms.match_sites(firms.load_night())
print(f"FIRMS night detections: {len(d)}, {d.date.min():%Y-%m-%d} to {d.date.max():%Y-%m-%d}")

for name, day in STARTUPS.items():
    t = pd.Timestamp(day)
    print(f"\n=== {name} ===")
    nc = startups.new_clusters(d, t - pd.Timedelta(days=60), t + pd.Timedelta(days=120))
    if nc.empty:
        print("New hot spots first seen from 2 months before to 4 months after: none")
    else:
        print("New hot spots first seen from 2 months before to 4 months after:")
        print(nc.round({"lat": 4, "lon": 4, "median_frp_mw": 2, "near_km": 1}).to_string(index=False))
    sc = startups.step_changes(d, t)
    print("\nKnown sites that got busiest (6 months before vs months 2-7 after), top 5:")
    print(sc.head(5).round(3).to_string(index=False) if len(sc) else "not enough clear passes")
