"""Step 4: heat-to-barrels ratio per field, and its error against reported output.

Simplest honest model: barrels/day = k_field x mean flare heat (MW) over the same period.
Fit k on past periods, test on later ones (never score on data used to fit).
"""
import warnings

import numpy as np
import pandas as pd


def field_heat(monthly: pd.DataFrame, fields: list[dict]) -> pd.DataFrame:
    """Map flare sites to fields and sum heat per field-month.

    `fields`: list of {"name", "flare_site_ids"}, e.g. built from fields.field_sites().
    """
    site_to_field = {sid: f["name"] for f in fields for sid in f.get("flare_site_ids", [])}
    m = monthly.assign(field=monthly.site_id.map(site_to_field)).dropna(subset=["field"])
    return m.groupby(["field", "month"], as_index=False)["mean_rh_mw"].sum()


def period_heat(fh: pd.DataFrame, field: str, start, end) -> float:
    months = pd.period_range(pd.Timestamp(start), pd.Timestamp(end), freq="M")
    sel = fh[(fh.field == field) & (fh.month.isin(months))]
    return sel["mean_rh_mw"].mean() if len(sel) else float("nan")


def fit_and_score(fh: pd.DataFrame, truth: pd.DataFrame, train_until) -> pd.DataFrame:
    """Fit k per field on periods ending before `train_until`, score later periods.

    truth must already be on a GROSS basis (convert working-interest figures first).
    """
    t = truth.copy()
    t["heat_mw"] = [period_heat(fh, r.field, r.period_start, r.period_end) for r in t.itertuples()]
    t = t.dropna(subset=["heat_mw"])
    t["period_end"] = pd.to_datetime(t["period_end"])
    train = t[t.period_end < pd.Timestamp(train_until)]
    k = (train.groupby("field")["value"].sum() / train.groupby("field")["heat_mw"].sum())
    k = k.replace([np.inf, -np.inf], np.nan).rename("k")  # zero heat in training: no usable ratio
    test = t[t.period_end >= pd.Timestamp(train_until)].join(k, on="field")
    unfit = sorted(test.loc[test.k.isna(), "field"].unique())
    if unfit:
        warnings.warn(f"No usable training data for {unfit}: their test rows are left unscored (NaN)", stacklevel=2)
    test["estimate"] = test["k"] * test["heat_mw"]
    test["error_pct"] = 100 * (test["estimate"] - test["value"]) / test["value"]
    return test[["field", "period_start", "period_end", "value", "estimate", "error_pct"]]
