"""Clouds over each flare site, from the VIIRS cloud mask of the same satellite pass (research, not a frozen rule).

The question (docs/CLOUDS.md): does the cloud mask tell better than rule-v1's clear-pass proxy whether a flare
*could* have been seen on a given night? If it does, a future rule-v3 can weight each night by its visibility.

Data: NASA's VIIRS cloud mask continuity product (CLDMSK_L2_VIIRS_NOAA20 and _SNPP), 6-minute swaths at 750 m,
public, downloaded with a NASA Earthdata token (secret EARTHDATA_TOKEN). One night granule covers all of Gabon.
For each site we summarise a ring from RING_IN to RING_OUT km around it: the flare pixel itself is left out,
because the mask tends to call a hot flare "cloud".

    python -m flarewatch.clouds --from 2026-09-01 --to 2026-11-30     # backfill (GitHub Actions: cloud-backfill)
    python -m flarewatch.clouds --file path/to/CLDMSK_...nc           # one local file
"""
import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import area, vnf
from .config import DATA

CMR = "https://cmr.earthdata.nasa.gov/search/granules.json"
PRODUCTS = {"N20": "CLDMSK_L2_VIIRS_NOAA20", "SNPP": "CLDMSK_L2_VIIRS_SNPP"}
BOX = (7.0, -5.0, 15.0, 2.9)                     # lon_min, lat_min, lon_max, lat_max (region box plus margin)
RING_IN, RING_OUT, CORE = 1.5, 8.0, 1.0          # km
OUT = DATA / "processed" / "cloud_sites.csv.gz"   # public: NASA data, per-site summaries only
NAME = re.compile(r"CLDMSK_L2_VIIRS_(NOAA20|SNPP)[._]A(\d{4})(\d{3})[._](\d{4})")
SAT = {"NOAA20": "N20", "SNPP": "SNPP"}


def sites() -> pd.DataFrame:
    s = vnf.all_sites()
    s = s[(s.category == "oil") & area.in_gabon(s.lat, s.lon)]
    return s[["site_id", "complex", "lat", "lon"]].reset_index(drop=True)


def granule_time(name: str):
    m = NAME.search(name)
    if not m:
        raise ValueError(f"Not a cloud mask file name: {name}")
    t = pd.Timestamp(f"{m[2]}-01-01") + pd.Timedelta(days=int(m[3]) - 1, hours=int(m[4][:2]), minutes=int(m[4][2:]))
    return SAT[m[1]], t


def summarise(path, s: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per site: ring pixels, share of 'confident clear' and 'clear' pixels, mean clear-sky confidence."""
    import netCDF4  # optional dependency, only for this research module
    from sklearn.neighbors import BallTree

    s = sites() if s is None else s
    sat, t = granule_time(Path(path).name)
    with netCDF4.Dataset(path) as d:
        lat = d["geolocation_data/latitude"][:].filled(np.nan)
        lon = d["geolocation_data/longitude"][:].filled(np.nan)
        icm = d["geophysical_data/Integer_Cloud_Mask"][:].filled(-1)
        csc = d["geophysical_data/Clear_Sky_Confidence"][:].filled(np.nan)
        night = getattr(d, "DayNightFlag", "Night")
    keep = (lat > BOX[1]) & (lat < BOX[3]) & (lon > BOX[0]) & (lon < BOX[2]) & (icm >= 0)
    if not keep.any():
        return pd.DataFrame()
    lat, lon, icm, csc = lat[keep], lon[keep], icm[keep], csc[keep]
    tree = BallTree(np.radians(np.c_[lat, lon]), metric="haversine")
    ind, dist = tree.query_radius(np.radians(s[["lat", "lon"]].to_numpy()), r=RING_OUT / 6371.0,
                                  return_distance=True)
    rows = []
    for (sid, cx), i, dkm in zip(s[["site_id", "complex"]].itertuples(index=False), ind, dist):
        dkm = dkm * 6371.0
        ring, core = i[dkm >= RING_IN], i[dkm < CORE]
        rows.append({"site_id": sid, "complex": cx, "satellite": sat, "granule_start": t, "date": t.normalize(),
                     "day_night": night, "ring_px": len(ring),
                     "ring_conf_clear": float((icm[ring] == 3).mean()) if len(ring) else np.nan,
                     "ring_clear": float(np.isin(icm[ring], (2, 3)).mean()) if len(ring) else np.nan,
                     "ring_csc": float(np.nanmean(csc[ring])) if len(ring) else np.nan,
                     "core_clear": float(np.isin(icm[core], (2, 3)).mean()) if len(core) else np.nan})
    out = pd.DataFrame(rows)
    return out[out.ring_px > 0]


def find_granules(start: str, end: str, sat: str = "N20") -> list[dict]:
    """Night granules over the box between start and end (inclusive dates), from NASA's CMR catalog."""
    import requests

    q = {"short_name": PRODUCTS[sat], "temporal": f"{start}T00:00:00Z,{end}T23:59:59Z",
         "bounding_box": ",".join(map(str, BOX)), "day_night_flag": "night", "page_size": 2000}
    entries, headers = [], {}
    while True:  # one answer holds at most 2000 granules: follow the catalog's paging header to the end
        r = requests.get(CMR, params=q, headers=headers, timeout=60)
        r.raise_for_status()
        page = r.json()["feed"]["entry"]
        entries += page
        after = r.headers.get("CMR-Search-After")
        if not (page and after):
            break
        headers = {"CMR-Search-After": after}
    out = []
    for e in entries:
        links = [x["href"] for x in e.get("links", []) if x["href"].endswith(".nc") and x["href"].startswith("https")]
        if links:
            out.append({"name": Path(links[0]).name, "url": links[0], "version": e.get("version_id", "")})
    # several collection versions can hold the same swath: keep the highest version of each granule time
    df = pd.DataFrame(out)
    if df.empty:
        return []
    df["key"] = df.name.str.extract(r"(A\d{7}[._]\d{4})", expand=False)
    df = df.sort_values("version").drop_duplicates("key", keep="last")
    return df.to_dict("records")


def download(url: str, folder: Path, token: str) -> Path:
    import requests

    dest = folder / Path(url).name
    with requests.get(url, headers={"Authorization": f"Bearer {token}"}, stream=True, timeout=300) as r:
        r.raise_for_status()
        if "text/html" in r.headers.get("Content-Type", ""):
            raise RuntimeError("Earthdata returned a login page: check EARTHDATA_TOKEN (tokens expire after 60 days)")
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return dest


def append(new: pd.DataFrame, out: Path = OUT) -> pd.DataFrame:
    old = pd.read_csv(out, parse_dates=["granule_start", "date"]) if out.exists() else pd.DataFrame()
    allr = pd.concat([old, new], ignore_index=True).drop_duplicates(["site_id", "satellite", "granule_start"],
                                                                     keep="last")
    out.parent.mkdir(parents=True, exist_ok=True)
    allr.sort_values(["granule_start", "site_id"]).to_csv(out, index=False)
    return allr


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="start")
    ap.add_argument("--to", dest="end")
    ap.add_argument("--sats", nargs="+", default=["N20"], choices=list(PRODUCTS))
    ap.add_argument("--file", nargs="+", type=Path, help="summarise local cloud mask files instead")
    a = ap.parse_args(argv)
    s = sites()
    if a.file:
        allr = append(pd.concat([summarise(f, s) for f in a.file], ignore_index=True))
        print(f"{len(a.file)} file(s) summarised; {len(allr)} rows in {OUT.relative_to(DATA.parent)}")
        return 0
    token = os.environ.get("EARTHDATA_TOKEN")
    if not (token and a.start and a.end):
        sys.exit("Needs --from, --to and the EARTHDATA_TOKEN environment variable (or --file).")
    done = set()
    if OUT.exists():
        o = pd.read_csv(OUT, usecols=["satellite", "granule_start"])
        done = set(zip(o.satellite, o.granule_start.astype(str).str[:16]))
    n = 0
    for sat in a.sats:
        for g in find_granules(a.start, a.end, sat):
            st, t = granule_time(g["name"])
            if (st, str(t)[:16]) in done:
                continue
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    p = download(g["url"], Path(tmp), token)
                    rows = summarise(p, s)
                except Exception as e:  # one bad granule must not stop a backfill
                    print(f"  skip {g['name']}: {e}")
                    continue
            if len(rows):
                append(rows)
                n += 1
                print(f"  {g['name']}: {len(rows)} sites")
    print(f"{n} new granule(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
