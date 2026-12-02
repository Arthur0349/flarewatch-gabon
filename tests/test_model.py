"""model.fit_and_score: no leakage between fit and test, and no silent garbage on missing data."""
import pandas as pd
import pytest

from flarewatch import model


def fh(field="A", heat=10.0, months=12):
    return pd.DataFrame({"field": field, "month": pd.period_range("2025-01", periods=months, freq="M"),
                         "mean_rh_mw": heat})


def quarters(field="A", values=(100, 100, 100, 100)):
    starts = pd.date_range("2025-01-01", periods=len(values), freq="QS")
    return pd.DataFrame({"field": field, "period_start": starts.strftime("%Y-%m-%d"),
                         "period_end": (starts + pd.offsets.QuarterEnd(0)).strftime("%Y-%m-%d"), "value": list(values)})


def test_only_periods_after_cutoff_are_scored():
    out = model.fit_and_score(fh(), quarters(), train_until="2025-07-01")
    assert (pd.to_datetime(out.period_end) >= "2025-07-01").all()
    assert len(out) == 2


def test_test_values_do_not_leak_into_fit():
    # Test quarters have wild values: the estimate must still come from the training ratio only
    out = model.fit_and_score(fh(), quarters(values=(100, 100, 999, 5)), train_until="2025-07-01")
    assert out.estimate.tolist() == pytest.approx([100, 100])


def test_field_without_training_data_warns_and_stays_unscored():
    truth = pd.concat([quarters("A"), quarters("B").iloc[2:]])  # B only has test periods
    heat = pd.concat([fh("A"), fh("B")])
    with pytest.warns(UserWarning, match="B"):
        out = model.fit_and_score(heat, truth, train_until="2025-07-01")
    assert out.loc[out.field == "B", "estimate"].isna().all()
    assert out.loc[out.field == "A", "estimate"].notna().all()


def test_zero_training_heat_gives_nan_not_inf():
    with pytest.warns(UserWarning):
        out = model.fit_and_score(fh(heat=0.0), quarters(), train_until="2025-07-01")
    assert out.estimate.isna().all()
