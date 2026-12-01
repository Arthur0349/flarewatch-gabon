"""Run everything: python -m flarewatch.pipeline (from the src/ folder, or with PYTHONPATH=src)."""
from .config import DATA
from . import ingest, cluster, aggregate

OUT = DATA / "processed"


def run() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    det = ingest.keep_flares(ingest.read_raw())
    det, sites = cluster.assign_sites(det)
    night = aggregate.nightly(det)
    month = aggregate.monthly(night)
    dark = aggregate.dark_sites(night)

    det.to_parquet(OUT / "detections.parquet", index=False)
    sites.to_csv(OUT / "sites.csv", index=False)
    night.to_parquet(OUT / "nightly.parquet", index=False)
    month.assign(month=month.month.astype(str)).to_csv(OUT / "monthly.csv", index=False)
    dark.to_csv(OUT / "dark_sites.csv", index=False)
    print(f"{len(det)} flare detections, {len(sites)} sites, {len(dark)} flagged dark (check for clouds)")


if __name__ == "__main__":
    run()
