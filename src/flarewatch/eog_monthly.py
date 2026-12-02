"""Load the EOG multi-year monthly site data (2012-04 to 2024-05) prepared for Gabon.

Files (in data/reference/):
  gabon_sites.csv              one row per EOG heat site, with type, 'complex' grouping and OSINT columns
  gabon_monthly_2012_2024.csv  one row per site per month

Key columns in the monthly file:
  mean_rh_mw         mean radiant heat of detections that month (MW)
  detect_rate_clear  share of CLEAR-sky observations with a detection (EOG 'pct'): cloud-corrected activity
  clear_obs          number of clear-sky observations that month (low = cloudy month, treat with care)
  bcm                EOG's estimate of gas flared that month (billion m3)
  active             1 if EOG flags the site active that month

Site IDs here are EOG catalog IDs, the same IDs used in data/reference/field_matches.csv.
"""
import pandas as pd

from .config import DATA

REF = DATA / "reference"


def sites(upstream_only: bool = True) -> pd.DataFrame:
    s = pd.read_csv(REF / "gabon_sites.csv")
    return s[s.type == "upstream"] if upstream_only else s


def monthly(upstream_only: bool = True, min_clear_obs: int = 2) -> pd.DataFrame:
    """Monthly site data in the shape model.field_heat expects (site_id, month, mean_rh_mw).

    Months with fewer than `min_clear_obs` clear observations are dropped as unreliable.
    """
    m = pd.read_csv(REF / "gabon_monthly_2012_2024.csv")
    if upstream_only:
        m = m[m.type == "upstream"]
    m = m[m.clear_obs >= min_clear_obs].copy()
    m["month"] = pd.PeriodIndex(m["month"], freq="M")
    return m.reset_index(drop=True)
