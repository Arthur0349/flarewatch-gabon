"""Field definitions read from data/reference: the single source for site IDs and known events.

field_matches.csv  one row per identified field: operator, EOG site IDs, confidence, evidence
events.csv         dated events per field (label = chart marker), and how the satellite scored on them
"""
import pandas as pd

from .config import DATA

REF = DATA / "reference"


def matches() -> pd.DataFrame:
    return pd.read_csv(REF / "field_matches.csv", dtype=str)


def field_sites() -> dict[str, list[int]]:
    """Field name -> EOG site IDs (rows without numeric IDs, e.g. new hot spots, are skipped)."""
    out = {}
    for _, r in matches().iterrows():
        ids = [int(x) for x in str(r["site_id"]).split(",") if x.strip().isdigit()]
        if ids:
            out[r["field"]] = ids
    return out


def sites_for(prefix: str) -> list[int]:
    """Site IDs of the first field whose name starts with `prefix` (e.g. 'Dussafu')."""
    for name, ids in field_sites().items():
        if name.startswith(prefix):
            return ids
    raise KeyError(f"No field starting with {prefix!r} in field_matches.csv")


def events() -> pd.DataFrame:
    e = pd.read_csv(REF / "events.csv", parse_dates=["date"])
    e["scored"] = e["scored"].eq("yes")
    return e


def score_summary() -> tuple[int, int]:
    """(events caught, events scored)."""
    s = events().query("scored")
    return int((s.result == "Caught").sum()), len(s)
