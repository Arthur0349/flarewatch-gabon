"""Does national flaring track national crude output? PYTHONPATH=src python analysis/national_check.py JODI_FILE

Default JODI_FILE: data/truth/jodi_gabon_crude.csv, the Gabon rows of the JODI-Oil World Database 'Extended Primary' CSVs
(REF_AREA=GA, ENERGY_PRODUCT=CRUDEOIL, FLOW_BREAKDOWN=INDPROD, UNIT_MEASURE=KBD).
"""
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from flarewatch import eog_monthly
from flarewatch.config import DATA

m = pd.read_csv(DATA / "reference" / "gabon_monthly_2012_2024.csv")
m = m[m.site_id.isin(eog_monthly.sites().site_id)]
nat = m.groupby("month").agg(bcm=("bcm", "sum"), heat=("mean_rh_mw", "sum"))
nat.index = pd.PeriodIndex(nat.index, freq="M")
j = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else DATA / "truth" / "jodi_gabon_crude.csv")
j["v"] = pd.to_numeric(j.OBS_VALUE, errors="coerce")
j = j.dropna(subset=["v"])
j = pd.Series(j.v.values, index=pd.PeriodIndex(j.TIME_PERIOD, freq="M"), name="kbd")
df = nat.join(j, how="inner")
print(f"{len(df)} months with both series ({df.index.min()} to {df.index.max()})")
for c in ["bcm", "heat"]:
    d = df[[c, "kbd"]].diff()
    gap = pd.Series([np.nan] + [(a - b).n for a, b in zip(df.index[1:], df.index[:-1])], index=df.index)
    d = d[gap == 1].dropna()  # month-on-month changes only (JODI has gaps)
    rho = spearmanr(d[c], d.kbd)
    print(f"{c}: month-on-month change rho {rho.statistic:.2f} (p {rho.pvalue:.2f}), "
          f"same direction {(np.sign(d[c]) == np.sign(d.kbd)).mean():.0%} of {len(d)}")
