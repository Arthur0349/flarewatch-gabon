"""Find oil-related OpenStreetMap features near each flare site: first-pass identification.

Uses the Geofabrik extract of Gabon (one plain file download, no fragile query server):

    1. Download https://download.geofabrik.de/africa/gabon-latest.osm.pbf into data/raw/
    2. PYTHONPATH=src python analysis/osm_candidates.py            # top unidentified complexes (C02-C15)
       PYTHONPATH=src python analysis/osm_candidates.py --all      # every oil flare site

Needs `pip install osmium`. Writes data/reference/osm_candidates.csv: one row per (site, OSM
feature) within `--radius-km`, nearest first. Review it, then copy confirmed matches into
field_matches.csv by hand. OSM data (c) OpenStreetMap contributors, ODbL.
"""
import argparse
import re

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from flarewatch import eog_monthly, fields
from flarewatch.config import DATA

PBF = DATA / "raw" / "gabon-latest.osm.pbf"
OUT = DATA / "reference" / "osm_candidates.csv"
HINTS = re.compile(r"Total|Perenco|Assala|Maurel|M&P|Vaalco|BW |Addax|Sinopec|Shell|Elf|Rabi|Gamba|Puits|Champ|Terminal|Centre de",
                   re.I)
MAN_MADE = {"petroleum_well", "works", "offshore_platform", "storage_tank", "pumping_station", "flare"}
INDUSTRIAL = {"oil", "gas", "wellsite", "well_cluster", "refinery"}
KIND_KEYS = ("man_made", "industrial", "landuse", "power", "amenity", "building")
R_KM = 6371.0


def keep(t: dict) -> bool:
    """Is this OSM tag set oil-related or a named industrial site?"""
    if t.get("man_made") in MAN_MADE or t.get("industrial") in INDUSTRIAL:
        return True
    if t.get("landuse") == "industrial" and t.get("name"):
        return True
    if HINTS.search(t.get("operator", "")):
        return True
    return bool(HINTS.search(t.get("name", ""))) and any(k in t for k in KIND_KEYS)


def row(kind_id: str, t: dict, lat: float, lon: float) -> dict:
    kind = next((f"{k}={t[k]}" for k in KIND_KEYS if k in t), "")
    return {"osm_id": kind_id, "name": t.get("name", ""), "operator": t.get("operator", ""), "kind": kind,
            "osm_lat": lat, "osm_lon": lon}


def read_pbf(path) -> pd.DataFrame:
    """Oil-related nodes and ways (way position = mean of its nodes) from an OSM file."""
    import osmium

    rows = []

    class H(osmium.SimpleHandler):
        def node(self, n):
            t = dict(n.tags)
            if t and keep(t):
                rows.append(row(f"node/{n.id}", t, n.location.lat, n.location.lon))

        def way(self, w):
            t = dict(w.tags)
            if t and keep(t):
                locs = [(nd.lat, nd.lon) for nd in w.nodes if nd.location.valid()]
                if locs:
                    lat, lon = np.mean(locs, axis=0)
                    rows.append(row(f"way/{w.id}", t, float(lat), float(lon)))

    H().apply_file(str(path), locations=True)
    return pd.DataFrame(rows, columns=["osm_id", "name", "operator", "kind", "osm_lat", "osm_lon"])


def near(sites: pd.DataFrame, feats: pd.DataFrame, radius_km: float) -> pd.DataFrame:
    """All (site, feature) pairs within radius_km, with distance."""
    if feats.empty or sites.empty:
        return pd.DataFrame()
    bt = BallTree(np.radians(feats[["osm_lat", "osm_lon"]]), metric="haversine")
    idx, dist = bt.query_radius(np.radians(sites[["lat", "lon"]]), r=radius_km / R_KM, return_distance=True)
    out = []
    for (_, s), ii, dd in zip(sites.iterrows(), idx, dist):
        if len(ii):
            out.append(feats.iloc[ii].assign(site_id=s.site_id, complex=s.complex, site_bcm=s.bcm_total, dist_km=dd * R_KM))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="every oil flare site, not just C02-C15")
    ap.add_argument("--radius-km", type=float, default=3.0)
    args = ap.parse_args()

    if not PBF.exists():
        raise SystemExit(f"Missing {PBF.relative_to(DATA.parent)}: download "
                         "https://download.geofabrik.de/africa/gabon-latest.osm.pbf into data/raw/")
    print(f"Reading {PBF.name}...")
    feats = read_pbf(PBF)
    print(f"  {len(feats)} oil-related or named industrial features in Gabon")

    s = eog_monthly.sites()
    known = {i for ids in fields.field_sites().values() for i in ids}
    s = s[~s.site_id.isin(known)]
    if not args.all:
        s = s[s.complex.isin([f"C{i:02d}" for i in range(2, 16)])]

    df = near(s, feats, args.radius_km)
    if df.empty:
        print("No OSM features near these sites.")
        return
    cols = ["complex", "site_id", "site_bcm", "dist_km", "name", "operator", "kind", "osm_id", "osm_lat", "osm_lon"]
    df = df[cols].sort_values(["site_bcm", "dist_km"], ascending=[False, True])
    df.round({"dist_km": 2, "site_bcm": 3}).to_csv(OUT, index=False)
    named = df[(df.name != "") | (df.operator != "")]
    print(f"\n{len(s)} sites checked, {df.site_id.nunique()} with OSM features nearby. "
          f"Wrote {len(df)} rows ({len(named)} named) to {OUT.relative_to(DATA.parent)}\n")
    pd.set_option("display.width", 200)
    print(named.groupby("complex", sort=False).head(4)[["complex", "site_id", "dist_km", "name", "operator", "kind"]]
          .round(2).to_string(index=False))


if __name__ == "__main__":
    main()
