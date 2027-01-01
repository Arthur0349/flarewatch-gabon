"""Consistency of the committed reference tables the dashboard reads."""
from flarewatch import eog_monthly, fields


def test_every_field_site_exists_in_catalog():
    catalog = set(eog_monthly.sites(upstream_only=False).site_id) | set(fields.extra_sites().site_id)
    for name, ids in fields.field_sites().items():
        assert set(ids) <= catalog, name


def test_extra_sites_do_not_collide_with_the_eog_catalog():
    x = fields.extra_sites()
    assert x.site_id.is_unique and (x.site_id >= 90001).all()
    assert not set(x.site_id) & set(eog_monthly.sites(upstream_only=False).site_id)
    assert set(x.flare_seen) <= {"yes", "no"} and set(x.imagery_checked) <= {"yes", "no"}
    assert x.lat.between(-4.5, 2.4).all() and x.lon.between(7.5, 14.6).all()


def test_field_labels_and_names_are_unique():
    import pandas as pd

    from flarewatch.config import DATA
    f = pd.read_csv(DATA / "reference" / "field_matches.csv", dtype=str)
    assert f.field.is_unique
    labels = f.label.dropna()
    assert labels.is_unique


def test_no_site_is_claimed_by_two_fields():
    ids = [i for v in fields.field_sites().values() for i in v]
    assert len(ids) == len(set(ids))


def test_frozen_rules_do_not_read_field_matches(monkeypatch):
    """Names are display only: both rules' site lists must build without field_matches.csv."""
    from flarewatch import vnf

    def boom():
        raise AssertionError("a frozen rule read field_matches.csv")
    monkeypatch.setattr(fields, "matches", boom)
    assert len(vnf.all_sites()) and len(eog_monthly.sites())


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


def test_site_checks_are_well_formed():
    c = fields.site_checks()
    assert c.complex.is_unique
    assert set(c.status) <= {"active", "inactive", "unclear", "exclude"}
    assert (c.nightfire_hot_files <= c.nightfire_files).all()
    assert fields.excluded_complexes() == {"C34"}


def test_excluded_complexes_never_count_as_oil_in_nightfire():
    from flarewatch import vnf
    s = vnf.all_sites()
    assert (s[s.complex == "C34"].category == "excluded").all()
