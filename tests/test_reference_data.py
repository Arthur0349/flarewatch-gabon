"""Consistency of the committed reference tables the dashboard reads."""
from flarewatch import eog_monthly, fields


def test_every_field_site_exists_in_catalog():
    catalog = set(eog_monthly.sites(upstream_only=False).site_id)
    for name, ids in fields.field_sites().items():
        assert set(ids) <= catalog, name


def test_events_point_to_known_fields():
    names = list(fields.field_sites())
    for f in fields.events().field.unique():
        assert any(n.startswith(f) for n in names), f


def test_scored_events_have_a_result():
    e = fields.events()
    assert e.loc[e.scored, "result"].notna().all()
    caught, scored = fields.score_summary()
    assert 0 < caught <= scored


def test_lead_days_counts_from_end_of_seen_month():
    import pandas as pd
    e = pd.DataFrame({"seen": ["2025-08", None], "announced": pd.to_datetime(["2025-10-15", None])})
    assert fields.lead_days(e).iloc[0] == 45
    assert pd.isna(fields.lead_days(e).iloc[1])


def test_field_matches_separate_facility_and_attribution_confidence():
    import pandas as pd

    from flarewatch.config import DATA
    f = pd.read_csv(DATA / "reference" / "field_matches.csv")
    levels = {"high", "medium", "low", "unknown"}
    assert set(f.facility_confidence) <= levels and set(f.attribution_confidence) <= levels
