"""Consistency of the alert review table (data/alerts/alert_review.csv) with the alert log."""
import pandas as pd

from flarewatch.config import DATA

STATUSES = {"pending", "confirmed", "partial", "corroborated", "unexplained", "false_alarm", "observation_artifact"}


def load():
    r = pd.read_csv(DATA / "alerts" / "alert_review.csv", parse_dates=["first_alarm", "first_disclosure"])
    log = pd.read_csv(DATA / "alerts" / "alerts.csv", parse_dates=["first_alarm"])
    return r, log


def test_statuses_are_known_and_reviews_point_to_logged_alerts():
    r, log = load()
    assert set(r.status) <= STATUSES
    keys = set(zip(log.unit, log.kind, log.first_alarm))
    assert all(k in keys for k in zip(r.unit, r.kind, r.first_alarm))
    assert not r.duplicated(["unit", "kind", "first_alarm"]).any()


def test_lead_days_is_first_disclosure_minus_first_alarm():
    r, _ = load()
    d = r.dropna(subset=["first_disclosure"])
    assert ((d.first_disclosure - d.first_alarm).dt.days == d.lead_days).all()
    assert r.loc[r.first_disclosure.isna(), "lead_days"].isna().all()


def test_truth_list_records_how_each_event_was_found():
    t = pd.read_csv(DATA / "reference" / "outage_truth.csv")
    assert set(t.found_via) <= {"disclosure_search", "alarm_review", "after_alarm", "prospective_sweep"}
