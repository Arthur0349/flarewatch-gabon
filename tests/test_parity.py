"""NRT/archive comparison counts passes missing from one version instead of dropping them."""
import pandas as pd

from flarewatch import parity


def rows(spec):
    return pd.DataFrame(spec, columns=["date", "satellite", "unit", "detected"])


def test_one_sided_rows_are_counted_not_dropped():
    nrt = rows([("2026-08-01", "N20", "C01", True), ("2026-08-02", "N20", "C01", True), ("2026-08-03", "N21", "C01", False)])
    sp = rows([("2026-08-01", "N20", "C01", True), ("2026-08-02", "N20", "C01", False), ("2026-08-04", "N21", "C01", True)])
    r = parity.compare_field_passes(nrt, sp)
    assert (r["both"], r["both_agree"], r["both_disagree"], r["nrt_only"], r["archive_only"]) == (2, 1, 1, 1, 1)
    assert r["agreement_matched"] == 0.5 and r["agreement_all"] == 0.25


def test_pass_lists_compared_both_ways():
    a = pd.DataFrame({"date": ["d1", "d2"], "satellite": ["N20", "N20"]})
    b = pd.DataFrame({"date": ["d2", "d3"], "satellite": ["N20", "N21"]})
    assert parity.compare_passes(a, b) == {"both": 1, "nrt_only": 1, "archive_only": 1}
