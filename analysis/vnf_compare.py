"""Nightfire vs FIRMS, same satellite, same nights: PYTHONPATH=src python analysis/vnf_compare.py

Needs VNF easy files in data/raw/vnf/ (licensed, local only). For each catalog complex, counts the nights on
which each source has at least one detection on its oil sites, over the nights present in both. Prints totals
only: nightly VNF series must not be published (licence 1f), so do not commit this script's raw output if
you change it to print per-night rows.
"""
import pandas as pd

from flarewatch import nightly, vnf
from flarewatch.config import DATA

m = vnf.match(vnf.load())
sn = vnf.site_nights(m)
det = pd.read_csv(DATA / "processed" / "night_site_detections.csv.gz", parse_dates=["acq_date"])
passes = pd.read_csv(DATA / "processed" / "night_passes.csv.gz", parse_dates=["acq_date"])
s = pd.read_csv(DATA / "reference" / "gabon_sites.csv")[["site_id", "complex", "category"]]

rows = []
for sat, g in sn.groupby("satellite"):
    nights = set(m[m.satellite == sat].night)
    with_firms = nights & set(passes[passes.satellite == sat].acq_date)
    f = det[(det.satellite == sat) & det.acq_date.isin(with_firms)].merge(s, on="site_id")
    f = f[f.category == "oil"]
    for c in sorted(s[s.category == "oil"].complex.unique(), key=lambda x: int(x[1:])):
        v_n = set(g[(g.complex == c) & g.night.isin(with_firms)].night)
        f_n = set(f[f.complex == c].acq_date)
        rows.append({"satellite": sat, "complex": c, "field": nightly.NAMES.get(c, ""), "nights": len(with_firms),
                     "nightfire": len(v_n), "firms": len(f_n), "firms_only": len(f_n - v_n)})
r = pd.DataFrame(rows)
pd.set_option("display.width", 160)
print(r[r.field != ""].to_string(index=False))
print(r.groupby("satellite")[["nightfire", "firms", "firms_only"]].sum().to_string())
cool = m[m.temp_k < 1300]
print(f"Detections below 1300 K: {len(cool)}, of which on catalog oil sites: {(cool.category == 'oil').sum()}")
