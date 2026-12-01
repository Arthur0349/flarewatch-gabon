"""Tests on FIRMS 2024-2026: PYTHONPATH=src python analysis/firms_tests.py"""
import pandas as pd
from flarewatch import firms

d = firms.match_sites(firms.load_night())

def period(x):
    return "2024 Jun-Dec" if x < pd.Timestamp("2025-01-01") else ("2025" if x < pd.Timestamp("2026-01-01") else "2026")

FIELDS = {
    "Dussafu (1347)": ([1347], "+20% output 2024->2025"),
    "Etame C01": ([1367, 1306, 1294, 1257], "-9% output 2024->2025"),
    "Ezanga cand. 1339": ([1339], "-6% output, but M&P flaring +24%"),
}
for name, (ids, truth) in FIELDS.items():
    c = firms.clear_pass_signal(d, ids)
    t = c.assign(p=c.date.map(period)).groupby("p").agg(clear=("detected", "size"), det_rate=("detected", "mean"), frp=("frp", "mean"))
    print(f"\n{name} | reported: {truth} | reference flares: {c.attrs['n_reference_flares']}")
    print(t.round(3).to_string())

c = firms.clear_pass_signal(d, [1339])
m = c.assign(m=c.date.dt.to_period("M")).groupby("m").agg(det_rate=("detected", "mean"), frp=("frp", "mean"))
print("\nEzanga outage test (pipeline problems Nov-Dec 2025): same months, two years")
print(m.loc[["2024-11", "2024-12", "2025-11", "2025-12"]].round(2).to_string())
