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
