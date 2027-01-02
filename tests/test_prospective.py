"""Pre-registered scoring rules (docs/PREREGISTRATION.md section 7 and amendment 1)."""
import pandas as pd

from flarewatch import prospective as p


def test_verdict_thresholds():
    assert p.verdict(2, 2, 2, 1, 0) == "inconclusive"   # fewer than 3 alarms
    assert p.verdict(3, 1, 1, 1, 0) == "inconclusive"   # 33% confirmed but a single event behind them
    assert p.verdict(3, 2, 2, 1, 0) == "supports"
    assert p.verdict(3, 2, 2, 0, 0) == "inconclusive"   # no alarm ahead of disclosure
    assert p.verdict(10, 1, 1, 1, 0) == "against"       # 10% <= chance
    assert p.verdict(1, 0, 0, 0, 3) == "against"        # three observable full stops missed


def test_clopper_pearson():
    assert p.clopper_pearson(0, 0) == (0.0, 1.0)
    lo, hi = p.clopper_pearson(1, 3)
    assert 0.008 <= lo <= 0.009 and 0.90 <= hi <= 0.91


def test_current_status_takes_latest_review():
    r = pd.DataFrame({"unit": ["C01", "C01"], "kind": ["drop", "drop"], "first_alarm": ["2027-03-01"] * 2,
                      "status": ["unexplained", "confirmed"], "reviewed_on": ["2027-04-01", "2027-08-01"]})
    assert p.current_status(r).status.tolist() == ["confirmed"]


def test_etame_correction():
    """Amendment 4: C01 is M'Bya. It leaves the primary fields; the frozen alarm code and log keep its old name."""
    from flarewatch import fields, nightly
    assert "Etame" not in p.PRIMARY and "Etame" in p.REGISTERED
    assert nightly.NAMES["C01"] == "Etame" and p.UNIT_NAMES["C01"] == "M'Bya"
    assert fields.sites_for("M'Bya") == [1367, 1306, 1294, 1257] and fields.sites_for("Etame") == [1281]
