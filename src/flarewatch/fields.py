"""Field definitions read from data/reference: the single source for site IDs and known events.

field_matches.csv  one row per identified field: operator, site IDs, confidence, evidence, map label
extra_sites.csv    flare sites and platforms missing from the EOG 2012-24 catalog (IDs 90001+), found with
                   Nightfire or Sentinel-2 and checked on imagery. Display and Nightfire matching only:
                   rule-v1 and FIRMS matching use the EOG catalog alone (eog_monthly.sites), so adding a
                   site here never changes the frozen alarm.
site_checks.csv    the last manual check of each complex on imagery (status active / inactive / unclear /
                   exclude, with Nightfire counts); 'exclude' (the SOGARA refinery) keeps a complex out of
                   Nightfire field signals. rule-v1 is frozen and does not read it.
events.csv         dated events per field (label = chart marker), how the satellite scored on them,
                   and for lead-time tests: `seen` (month the satellite shows it) and `announced`
                   (date of the operator's first public statement)
"""
import pandas as pd

from .config import DATA

REF = DATA / "reference"


def matches() -> pd.DataFrame:
    return pd.read_csv(REF / "field_matches.csv", dtype=str)


def extra_sites() -> pd.DataFrame:
    return pd.read_csv(REF / "extra_sites.csv")


def site_checks() -> pd.DataFrame:
    return pd.read_csv(REF / "site_checks.csv")


def excluded_complexes() -> set[str]:
    return set(site_checks().query("status == 'exclude'").complex)


def field_sites() -> dict[str, list[int]]:
    """Field name -> site IDs (EOG catalog IDs, or 90001+ for extra_sites.csv)."""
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
