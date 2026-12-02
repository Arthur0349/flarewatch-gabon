"""Step 3: nightly heat per site, monthly totals, and dark-site (outage) flags.

Key caveat: a night with no detection can mean cloud, not a dead flare.
Until a clear-sky mask is wired in (VIIRS cloud product), `clear_nights` is
passed in by you; by default every night is treated as clear, which
OVERSTATES outages. Treat dark flags as 'to check', not as facts.
"""
import pandas as pd

from .config import load_settings


def nightly(df: pd.DataFrame) -> pd.DataFrame:
    """Sum radiant heat per site per night (a site can have several pixels)."""
    return (df[df.site_id >= 0]
            .groupby(["site_id", "date"], as_index=False)["radiant_heat_mw"].sum())


def monthly(night: pd.DataFrame) -> pd.DataFrame:
    """Mean nightly heat per site per month, plus how many nights it was seen."""
    m = night.assign(month=night["date"].dt.to_period("M"))
    return (m.groupby(["site_id", "month"], as_index=False)
             .agg(mean_rh_mw=("radiant_heat_mw", "mean"), nights_seen=("date", "nunique")))


def dark_sites(night: pd.DataFrame, clear_nights: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    """Sites not detected on the last N clear nights of the record."""
    n = load_settings()["outage"]["dark_clear_nights"]
    if clear_nights is None:
        clear_nights = pd.DatetimeIndex(sorted(night["date"].unique()))
    recent = clear_nights.sort_values()[-n:]
    seen_recently = set(night[night["date"].isin(recent)].site_id)
    last_seen = night.groupby("site_id")["date"].max()
    dark = last_seen[~last_seen.index.isin(seen_recently)]
    return dark.rename("last_seen").reset_index()
