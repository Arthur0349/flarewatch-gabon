"""Step 1: read VIIRS Nightfire (VNF) nightly CSVs and keep Gabon detections.

How to get the files: log in at https://eogdata.mines.edu, open the VNF product
page, and download nightly CSVs into data/raw/ (start with one month by hand).
Automated download comes later, once you know the exact file URLs and token flow.
"""
from pathlib import Path

import pandas as pd

from .config import DATA, load_settings


def read_raw(raw_dir: Path = DATA / "raw") -> pd.DataFrame:
    """Read every CSV (or .csv.gz) in data/raw, clip to the region, rename columns."""
    s = load_settings()
    cols, box = s["vnf_columns"], s["region"]
    files = sorted(list(raw_dir.glob("*.csv")) + list(raw_dir.glob("*.csv.gz")))
    if not files:
        raise FileNotFoundError(f"No VNF files in {raw_dir}. Download some first.")

    frames = []
    for f in files:
        df = pd.read_csv(f, low_memory=False)
        missing = [c for c in cols.values() if c not in df.columns]
        if missing:
            raise KeyError(
                f"{f.name} lacks columns {missing}. Edit vnf_columns in config/settings.yaml. "
                f"Columns found: {list(df.columns)[:20]}"
            )
        df = df[list(cols.values())].rename(columns={v: k for k, v in cols.items()})
        frames.append(df)

    df = pd.concat(frames, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"], errors="coerce", utc=True).dt.tz_localize(None).dt.normalize()
    df = df.dropna(subset=["date", "lat", "lon"])
    in_box = df["lon"].between(box["lon_min"], box["lon_max"]) & df["lat"].between(box["lat_min"], box["lat_max"])
    return df[in_box].reset_index(drop=True)


def keep_flares(df: pd.DataFrame) -> pd.DataFrame:
    """Drop cooler detections (mostly bush fires). Missing temperatures are dropped too."""
    s = load_settings()["filters"]
    return df[df["temp_k"] >= s["min_temp_k"]].reset_index(drop=True)
