"""Build the compact committed history from the raw FIRMS CSVs (run once, locally):
python analysis/build_history.py

Writes data/processed/night_site_detections.csv.gz (night detections within 1 km of oil flare sites)
and data/processed/night_passes.csv.gz (every satellite night pass with a detection in the box).
"""
import glob

import pandas as pd

from flarewatch import live
from flarewatch.config import DATA

files = glob.glob(str(DATA / "raw" / "firms" / "*.csv"))
d = pd.concat([pd.read_csv(f, dtype={"version": str, "acq_time": str}) for f in files], ignore_index=True)
det, passes = live.split(live.normalise(d))
det.sort_values(["acq_date", "acq_time", "satellite"]).to_csv(live.DET_FILE, index=False)
passes.sort_values(["acq_date", "satellite"]).to_csv(live.PASS_FILE, index=False)
print(f"{len(det)} oil-site detections, {len(passes)} passes, {passes.acq_date.min()} to {passes.acq_date.max()}")
