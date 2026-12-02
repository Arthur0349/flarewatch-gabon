"""Reproduce the first calibration: PYTHONPATH=src python analysis/first_calibration.py"""
import numpy as np
import pandas as pd

from flarewatch import eog_monthly

m = eog_monthly.monthly(min_clear_obs=2)
m["q"] = m.month.dt.asfreq("Q")
m["year"] = m.month.dt.year
t = pd.read_csv("data/truth/production_quarterly.csv", parse_dates=["period_start", "period_end"])
t = t[t.period_end <= "2023-12-31"]  # satellite monthly data ends May 2024

def run(site, field, freq, train_until):
    g = t[t.field.str.startswith(field)].copy()
    days = (g.period_end - g.period_start).dt.days
    g = g[days < 100] if freq == "Q" else g[days > 300]
    key = g.period_start.dt.to_period(freq) if freq == "Q" else g.period_start.dt.year
    truth = pd.Series(g.gross_bopd.values, index=key).dropna()
    sig = m[m.site_id == site].groupby("q" if freq == "Q" else "year").mean_rh_mw.mean()
    df = pd.DataFrame({"heat": sig, "truth": truth}).dropna()
    yr = df.index.year if freq == "Q" else df.index
    tr, te = df[yr <= train_until], df[yr > train_until]
    k = tr.truth.sum() / tr.heat.sum()
    err = (100 * (k * te.heat - te.truth) / te.truth).abs().mean()
    base = (100 * (tr.truth.mean() - te.truth) / te.truth).abs().mean()
    d = df.diff().dropna()
    hit = (np.sign(d.heat) == np.sign(d.truth)).mean()
    print(f"{field:8s} level error {err:5.1f}% | naive baseline {base:5.1f}% | direction right {hit:.0%} of {len(d)} moves")

run(1339, "Ezanga", "Q", 2021)
run(1347, "Dussafu", "A", 2021)
