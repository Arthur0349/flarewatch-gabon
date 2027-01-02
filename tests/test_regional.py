"""West Africa tables, and the display-only watch on the Nigerian fields."""
import json
from datetime import date

import pandas as pd
import pytest

from flarewatch import regional as rg


def test_flare_table():
    f = rg.flares()
    assert f.flare_id.is_unique and len(f) == 454
    assert f.level.value_counts().to_dict() == {"confirmed": 343, "probable": 91, "weak": 7, "unnamed": 7, "platform": 6}
    assert f.lat.between(-13, 7.5).all() and f.lon.between(2, 15.5).all()
    assert (f.loc[f.level.isin(["confirmed", "probable"]), "name"] != "").all()
    assert (f.loc[f.level == "confirmed", "evidence"] != "").all()


def test_volumes_and_countries_agree_with_the_flare_table():
    f, v, c = rg.flares(), rg.volumes(), rg.countries()
    assert set(v.flare_id) <= set(f.flare_id) and (v.bcm >= 0).all()
    assert set(c.country) == set(f.country)
    assert v.year.min() == 2012 and v.year.max() == 2025


def test_live_fields_are_the_registered_ones_and_point_to_their_flare():
    lf, f = rg.live_fields(), rg.flares().set_index("flare_id")
    assert list(lf.field) == ["Dussafu", "Ezanga", "Agbami", "Erha", "Bonga", "Usan", "Abo", "Yoho", "Akpo", "EA"]
    for r in lf.itertuples():
        assert r.country == f.country[r.flare_id] and r.field.lower() in f["name"][r.flare_id].lower(), r.field


def test_stops_have_dates_cause_and_source():
    s = rg.stops()
    assert len(s) == 40 and s.start.notna().all() and s.source.str.startswith("http").all()
    assert (s.end.dropna() >= s.start[s.end.notna()]).all()
    assert set(s.type) <= {"planned", "unplanned", "unknown"}
    assert set(s.flare.dropna().astype(str).str.split(r"[;, ]+").explode().astype(float)) <= set(rg.flares().flare_id)


def test_usual_output_looks_back_only(monkeypatch, tmp_path):
    pd.DataFrame({"month": [f"2024-0{i}" for i in range(1, 8)], "field": "A", "terminal": "A",
                  "kbd": [10, 10, 10, 10, 10, 10, 2]}).to_csv(tmp_path / "nigeria_output.csv", index=False)
    monkeypatch.setattr(rg, "TRUTH", tmp_path)
    o = rg.output()
    assert o.usual.isna().sum() == 3 and o.usual.iloc[-1] == 10 and o.share.iloc[-1] == pytest.approx(0.2)


def test_trial_fields_stand_alone_as_units():
    s = rg.sites()
    for r in rg.live_fields().query("country == 'Nigeria'").itertuples():
        assert list(s.site_id[s.unit == r.field]) == [r.flare_id]


def test_detections_keep_the_pass_even_without_a_flare():
    s = pd.DataFrame({"site_id": [7], "lat": [4.0], "lon": [5.0]})
    d = pd.DataFrame({"acq_date": ["2026-01-01"] * 2 + ["2026-01-02"], "satellite": "N20",
                      "latitude": [4.001, 4.002, 5.5], "longitude": [5.0, 5.0, 8.0]})
    got = rg.detections(d, s)
    assert got.values.tolist() == [["2026-01-01", "N20", 0], ["2026-01-01", "N20", 7], ["2026-01-02", "N20", 0]]


def test_status_words():
    days = pd.date_range("2026-01-01", "2026-06-30")
    cl = pd.concat([pd.DataFrame({"date": days, "satellite": "N20", "unit": "Agbami", "detected": True}),
                    pd.DataFrame({"date": days, "satellite": "N20", "unit": "EA", "detected": False}),
                    pd.DataFrame({"date": days[:-28], "satellite": "N20", "unit": "Abo", "detected": True})])
    st = {x["field"]: x for x in rg.status(cl, days[-1])}
    assert (st["Agbami"]["state"], st["EA"]["state"], st["Abo"]["state"]) == ("normal", "too faint", "cloudy")
    assert st["Agbami"]["seen_28d"] == 28


def test_daily_run_appends_and_leaves_history_alone(monkeypatch, tmp_path):
    monkeypatch.setattr(rg, "RECENT", tmp_path / "recent.csv")
    monkeypatch.setattr(rg, "STATUS", tmp_path / "status.json")
    monkeypatch.setenv("FIRMS_MAP_KEY", "x")
    a = rg.flares().set_index("flare_id").loc[rg.live_fields().set_index("field").flare_id["Agbami"]]
    monkeypatch.setattr(rg, "fetch", lambda key, since, today: pd.DataFrame(
        {"acq_date": ["2027-01-01"], "satellite": ["N20"], "latitude": [a.lat], "longitude": [a.lon]}))
    before = rg.HISTORY.read_bytes()
    rg.main()
    rg.main()                                                       # the same nights twice give the same file
    r = pd.read_csv(rg.RECENT)
    assert len(r) == 2 and set(r.site_id) == {0, a.name}
    assert rg.HISTORY.read_bytes() == before
    st = json.loads(rg.STATUS.read_text())
    assert st["data_until"] == "2027-01-01" and len(st["fields"]) == 8


def test_an_api_error_never_shows_the_key(monkeypatch):
    class R:
        status_code, text = 403, "no"
    monkeypatch.setattr(rg.requests, "get", lambda *a, **k: R)
    with pytest.raises(RuntimeError) as e:
        rg.fetch("SECRET", date(2027, 1, 1), date(2027, 1, 2))
    assert "SECRET" not in str(e.value)
