"""The public Nightfire extract: nothing is written that disagrees with what was published."""
import sys

import pandas as pd
import pytest

from flarewatch import rule_v2
from flarewatch.config import DATA, ROOT

sys.path.insert(0, str(ROOT / "analysis"))
import export_nightfire as x  # noqa: E402

LOG = ["logged_on", "rule", "unit", "kind", "first_alarm", "last_alarm", "salt", "sha256"]


def test_rule_v2_drops_are_read_from_the_first_section_only():
    text = ("== rule-v2 ==\nGabon, all drops: Dussafu 2025-08-17 to 2025-09-20\nNigeria, all drops: Yoho 2025-10-10 to 2025-12-01; EA 2026-06-01 to 2026-06-09\n"
            "== rule-v2-1400k ==\nGabon, all drops: Ezanga 2025-12-01 to 2025-12-09\n")
    d = x.v2_from_report(text)
    assert list(d.field) == ["Dussafu", "Yoho", "EA"] and list(d.country) == ["Gabon", "Nigeria", "Nigeria"]


def test_past_alarms_are_refused_if_totals_differ():
    none = pd.DataFrame({"field": ["Yoho"], "country": ["Nigeria"], "start": pd.to_datetime(["2025-10-10"]), "end": pd.to_datetime(["2025-12-01"])})
    with pytest.raises(SystemExit, match="Nothing written"):
        x.past(none, none)


def log(path, salt="s", unit="C28", sha=None):
    row = ["2027-01-08", "rule-v2", unit, "drop", "2027-01-05", "2027-01-06", salt]
    row.append(sha or rule_v2.digest(salt, unit, "drop", "2027-01-05", "rule-v2"))
    pd.DataFrame([row], columns=LOG).to_csv(path, index=False)


def test_live_alarms_need_a_true_hash(tmp_path, monkeypatch):
    monkeypatch.setattr(x, "unit_names", lambda s: {("Gabon", "C28"): "Dussafu"})
    p, missing = tmp_path / "v2.csv", tmp_path / "none.csv"
    log(p)
    a, others = x.live({}, p, missing)
    assert list(a.field) == ["Dussafu"] and others == 0
    log(p, sha="0" * 64)
    with pytest.raises(SystemExit, match="own hash"):
        x.live({}, p, missing)


def test_alarms_outside_the_trial_are_counted_not_named(tmp_path, monkeypatch):
    monkeypatch.setattr(x, "unit_names", lambda s: {("Gabon", "C28"): "Dussafu"})
    log(tmp_path / "v3.csv", unit="N999")
    a, others = x.live({}, tmp_path / "none.csv", tmp_path / "v3.csv")
    assert a.empty and others == 1


def test_published_live_alarms_match_the_hashes_committed_before():
    f = DATA / "nightfire" / "live_alarms.csv"
    if not f.exists():
        pytest.skip("no extract yet")
    committed = set()
    for name in ("rule_v2_commitments.csv", "rule_v3_commitments.csv"):
        p = DATA / "alerts" / name
        if p.exists():
            committed |= set(pd.read_csv(p).sha256)
    for r in pd.read_csv(f, dtype=str).itertuples():
        assert rule_v2.digest(r.salt, r.unit, r.kind, r.first_alarm, r.rule) == r.sha256 and r.sha256 in committed
