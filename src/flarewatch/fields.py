"""Field definitions read from data/reference: the single source for site IDs and known events.

field_matches.csv  one row per identified field: operator, EOG site IDs, confidence, evidence
events.csv         dated events per field (label = chart marker), how the satellite scored on them,
                   and for lead-time tests: `seen` (month the satellite shows it) and `announced`
                   (date of the operator's first public statement)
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
    e = pd.read_csv(REF / "events.csv", parse_dates=["date", "announced"])
    e["scored"] = e["scored"].eq("yes")
    e["lead_days"] = lead_days(e)
    return e


def lead_days(e: pd.DataFrame) -> pd.Series:
    """Days between the satellite signal being usable and the operator's announcement.

    Conservative: a monthly signal only counts once its month has closed, so the clock starts
    at the END of the `seen` month. Negative = the operator spoke first.
    """
    seen_end = pd.PeriodIndex(e["seen"], freq="M").end_time.normalize()
    return (pd.to_datetime(e["announced"]) - seen_end).dt.days


def score_summary() -> tuple[int, int]:
    """(events caught, events scored)."""
    s = events().query("scored")
    return int((s.result == "Caught").sum()), len(s)
