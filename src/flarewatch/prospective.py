"""Scoring of the prospective test, exactly as fixed in docs/PREREGISTRATION.md (sections 7 and amendment 1)."""
import pandas as pd
from scipy.stats import beta

PRIMARY = ("Dussafu", "Ezanga")  # amendment 4: the unit registered as Etame (C01) is M'Bya
REGISTERED = ("Etame", "Dussafu", "Ezanga")  # as first registered, still reported
UNIT_NAMES = {"C01": "M'Bya"}  # shown instead of the name kept in the frozen log
WINDOW = ("2026-12-03", "2028-12-02")
CHANCE = 0.14  # same-season null precision, 2012-2026


def clopper_pearson(k: int, n: int, level: float = 0.95) -> tuple:
    """Exact binomial confidence interval for k successes out of n."""
    if n == 0:
        return (0.0, 1.0)
    a = (1 - level) / 2
    lo = 0.0 if k == 0 else float(beta.ppf(a, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a, k + 1, n - k))
    return (round(lo, 3), round(hi, 3))


def current_status(review: pd.DataFrame) -> pd.DataFrame:
    """Latest review row per alarm (the review file is append-only)."""
    r = review.assign(_order=range(len(review)))
    r = r.sort_values(["reviewed_on", "_order"])
    return r.groupby(["unit", "kind", "first_alarm"], as_index=False).last().drop(columns="_order")


def verdict(n_alarms: int, n_confirmed: int, n_events_confirmed: int, n_positive_lead: int, n_missed_observable: int) -> str:
    """Section 7 with amendment 1: 'supports' needs the confirmed alarms to cover at least 2 distinct events."""
    if n_alarms >= 3 and n_confirmed / n_alarms >= 0.30 and n_positive_lead >= 1 and n_events_confirmed >= 2:
        return "supports"
    if (n_alarms >= 3 and n_confirmed / n_alarms <= CHANCE) or n_missed_observable >= 3:
        return "against"
    return "inconclusive"
