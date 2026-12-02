"""Summarise the raw FIRMS CSVs into one small monthly file per field, safe to commit.

The raw FIRMS files stay out of git (too big). This summary lets the online dashboard
show the 2024-2026 panel without them:

    PYTHONPATH=src python analysis/export_firms_monthly.py
"""
import pandas as pd

from flarewatch import fields, firms
from flarewatch.config import DATA

OUT = DATA / "reference" / "firms_monthly_fields.csv"

d = firms.match_sites(firms.load_night())
rows = []
for name, ids in fields.field_sites().items():
    c = firms.clear_pass_signal(d, ids)
    m = firms.monthly_signal(c).assign(field=name, n_reference_flares=c.attrs["n_reference_flares"])
    rows.append(m)
out = pd.concat(rows, ignore_index=True)[["field", "date", "heat", "det_rate", "passes", "n_reference_flares"]]
out["date"] = out.date.dt.strftime("%Y-%m")
out.round(3).to_csv(OUT, index=False)
print(f"Wrote {len(out)} rows for {out.field.nunique()} fields to {OUT.relative_to(DATA.parent)}")
