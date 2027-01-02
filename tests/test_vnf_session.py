"""tools/vnf_session.py: plans, file names, cropping and ingest, on synthetic files (no EOG access)."""
import datetime as dt
import gzip
import importlib.util
import json
import threading
import urllib.request

import pandas as pd
import pytest
import yaml

from flarewatch import vnf
from flarewatch.config import ROOT

spec = importlib.util.spec_from_file_location("vnf_session", ROOT / "tools" / "vnf_session.py")
vs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vs)

HEADER = "id,Lat_GMTCO,Lon_GMTCO,Date_Mscan,Temp_primary,RH_primary,Cloud_Mask_Fixed,id_iremitter\n"
ROWS = ("1,-3.8574,10.9462,2026-12-01 00:24:58+00:00,1639,5.06,0,1279\n"   # Etame, inside
        "2,42.72,24.16,2026-12-01 00:25:00+00:00,902,2.05,0,\n"              # Bulgaria, outside
        "3,-4.8,7.2,2026-12-01 00:25:01+00:00,1700,1.0,0,\n"                 # just outside the Gabon region
        "4,4.55,4.62,2026-12-01 00:25:02+00:00,1800,9.0,0,\n")               # offshore Nigeria


@pytest.fixture
def cfg():
    return vs.settings()


def test_defaults_match_settings_yaml():
    s = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text())["vnf_download"]
    assert s == vs.DEFAULTS


def test_download_box_contains_the_gabon_region_and_the_old_crop(cfg):
    region = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text())["region"]
    for small in (region, vs.GABON_ONLY):
        assert all(cfg["box"][k] <= small[k] for k in ("lon_min", "lat_min"))
        assert all(cfg["box"][k] >= small[k] for k in ("lon_max", "lat_max"))


def test_file_names_follow_the_version_split_and_the_reader_accepts_them(cfg):
    cases = {dt.date(2026, 12, 1): "VNF_j01_d20261201_eog_v40.easy.csv",
             dt.date(2025, 12, 8): "VNF_j01_d20251208_eog_v40.easy.csv",
             dt.date(2025, 12, 7): "VNF_j01_d20251207_noaa_v30-ez.csv.gz",
             dt.date(2025, 8, 15): "VNF_j01_d20250815_noaa_v30-ez.csv.gz",
             dt.date(2014, 3, 15): "VNF_npp_d20140315_noaa_v21.ez.csv.gz"}  # S-NPP only before 2018
    for night, name in cases.items():
        it = vs.item("j01", night, cfg)
        assert it["name"] == name and it["url"].endswith(f"/{it['version']}/{name}")
        assert vnf.parse_name(name)["night"].date() == night


def test_weekly_plan_starts_after_the_latest_night_held(tmp_path, cfg):
    today = dt.date(2026, 12, 5)
    first = vs.weekly_plan(cfg, today, ["j01"], raw=tmp_path)
    assert [p["night"] for p in first] == [f"2026-11-{d}" for d in range(28, 31)] + [f"2026-12-0{d}" for d in range(1, 5)]
    (tmp_path / "VNF_j01_d20261202_eog_v40.easy.csv").write_text(HEADER)
    (tmp_path / "absent_on_eog.txt").write_text("j01_20261203\n")  # too recent: asked again
    assert [p["night"] for p in vs.weekly_plan(cfg, today, ["j01"], raw=tmp_path)] == ["2026-12-03", "2026-12-04"]
    later = dt.date(2026, 12, 9)  # now old enough: the absent mark holds
    assert "2026-12-03" not in [p["night"] for p in vs.weekly_plan(cfg, later, ["j01"], raw=tmp_path)]
    two = vs.weekly_plan(cfg, today, None, raw=tmp_path)
    assert [p["sat"] for p in two] == ["j01", "j02", "j01", "j02"]


def test_targeted_plan_is_in_priority_order_and_skips_what_is_held(tmp_path, cfg):
    plan = vs.targeted_plan(cfg, raw=tmp_path)
    assert len({p["key"] for p in plan}) == len(plan)
    assert "(exact)" in plan[0]["why"]
    assert all(p["sat"] == "npp" for p in plan if p["night"] < "2018-06-01")
    (tmp_path / plan[0]["name"]).write_text(HEADER)
    assert plan[0]["key"] not in {p["key"] for p in vs.targeted_plan(cfg, raw=tmp_path)}


def test_canonical_name_survives_browser_renaming():
    assert vs.canonical("VNF_j01_d20261201_eog_v40.easy (1).csv") == "VNF_j01_d20261201_eog_v40.easy.csv"
    assert vs.canonical("VNF_j01_d20250815_noaa_v30-ez.csv") == "VNF_j01_d20250815_noaa_v30-ez.csv"  # Safari un-gzipped
    assert vs.canonical("VNF_j01_d20261201_eog_v40.kmz") is None


def test_ingest_crops_to_the_download_box_and_deletes_the_download(tmp_path, cfg):
    dl, raw = tmp_path / "dl", tmp_path / "raw"
    dl.mkdir()
    src = dl / "VNF_j01_d20261201_eog_v40.easy (1).csv"
    src.write_text(HEADER + ROWS)
    r = vs.ingest_file(src, cfg, raw)
    assert (r["total"], r["kept"]) == (4, 3) and not src.exists()
    d = vnf.load(raw)  # the package reader takes the cropped file as it is
    assert len(d) == 1  # the reader still keeps only the Gabon region
    assert (raw / "ingest_log.csv").exists()


def test_gzip_files_stay_gzip(tmp_path, cfg):
    src = tmp_path / "VNF_j01_d20250815_noaa_v30-ez.csv.gz"
    with gzip.open(src, "wt") as f:
        f.write(HEADER.replace("Temp_primary", "Temp_BB") + ROWS)
    vs.ingest_file(src, cfg, tmp_path / "raw")
    with gzip.open(tmp_path / "raw" / src.name, "rt") as f:
        assert len(f.read().splitlines()) == 4


@pytest.mark.parametrize("ext", ["", ".gz"])
def test_widening_a_night_adds_rows_and_never_touches_the_gabon_ones(tmp_path, cfg, ext):
    raw, name = tmp_path / "raw", "VNF_j01_d20261201_eog_v40.easy.csv" + ext
    raw.mkdir()
    held = HEADER + "".join(ROWS.splitlines(True)[::2])  # what the old crop stored
    (raw / name).write_bytes(gzip.compress(held.encode()) if ext else held.encode())
    assert [p["night"] for p in vs.widen_plan(cfg, raw=raw)] == ["2026-12-01"]
    assert vs.widen_plan(cfg, start=dt.date(2026, 12, 2), raw=raw) == []
    before = vnf.load(raw)
    src = tmp_path / "VNF_j01_d20261201_eog_v40.easy.csv"
    src.write_text(HEADER + ROWS.replace("1639,5.06", "1500,9.99"))  # EOG reprocessed the Gabon detection
    vs.ingest_file(src, cfg, raw)
    assert [p.name for p in raw.glob("VNF_*")] == [name]  # still one file for the night
    after = vs.read_text(raw / name)
    assert after == held + ROWS.splitlines(True)[3]
    pd.testing.assert_frame_equal(vnf.load(raw), before)
    assert vs.widen_plan(cfg, raw=raw) == []  # done: not asked again


def test_a_failed_widening_leaves_the_held_file_alone(tmp_path, cfg):
    raw, name = tmp_path / "raw", "VNF_j01_d20261201_eog_v40.easy.csv"
    raw.mkdir()
    (raw / name).write_text(HEADER + ROWS.splitlines(True)[0])
    for body in ("<html>expired</html>", HEADER, "x," + HEADER + "9," + ROWS.splitlines(True)[3]):
        (tmp_path / name).write_text(body)
        with pytest.raises(vs.Rejected):
            vs.ingest_file(tmp_path / name, cfg, raw)
        assert (raw / name).read_text() == HEADER + ROWS.splitlines(True)[0]


@pytest.mark.parametrize("body,msg", [("<!DOCTYPE html><html>login</html>", "HTML"), (HEADER, "aucune"), ("", "vide"),
                                      ("a,b\n1,2\n", "colonnes")])
def test_bad_downloads_are_rejected(tmp_path, cfg, body, msg):
    src = tmp_path / "VNF_j01_d20261201_eog_v40.easy.csv"
    src.write_text(body)
    with pytest.raises(vs.Rejected, match=msg):
        vs.ingest_file(src, cfg, tmp_path / "raw")
    assert src.exists()


def test_session_waits_for_a_stable_size_then_ingests_and_reports(tmp_path, cfg):
    dl, raw = tmp_path / "dl", tmp_path / "raw"
    dl.mkdir()
    plan = [vs.item("j01", dt.date(2026, 12, 1), cfg)]
    s = vs.Session(plan, cfg, dl, raw)
    (dl / "VNF_j01_d20261201_eog_v40.easy.csv.crdownload").write_text("partial")
    (dl / "VNF_j01_d20261201_eog_v40.easy.csv").write_text(HEADER + ROWS)
    s.scan()
    assert not s.done  # first sighting: size not yet confirmed
    s.scan()
    assert "j01_20261201" in s.done and (dl / "VNF_j01_d20261201_eog_v40.easy.csv.crdownload").exists()
    (dl / "VNF_j02_d20261201_eog_v40.easy.csv").write_text("<html>expired</html>")
    s.scan(), s.scan()
    assert s.status()["errors"][0]["msg"].startswith("page HTML")
    s.skip("npp_20261201")
    assert "npp_20261201" in vs.have(raw, dt.date(2026, 12, 9))


def test_a_night_without_detection_is_marked_absent_not_asked_again(tmp_path, cfg):
    dl, raw = tmp_path / "dl", tmp_path / "raw"
    dl.mkdir()
    s = vs.Session([vs.item("j01", dt.date(2022, 12, 1), cfg)], cfg, dl, raw)
    f = dl / "VNF_j01_d20221201_noaa_v30-ez.csv.gz"
    f.write_text(HEADER)
    s.scan(), s.scan()
    assert s.status() == {"done": {}, "skipped": ["j01_20221201"], "errors": []} and not f.exists()


def test_local_page_serves_status_and_never_calls_eog(tmp_path, cfg, monkeypatch):
    cfg = dict(cfg, port=18765)
    s = vs.Session([vs.item("j01", dt.date(2026, 12, 1), cfg)], cfg, tmp_path, tmp_path / "raw")
    calls = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: calls.append(a) or (_ for _ in ()).throw(RuntimeError))
    t = threading.Thread(target=vs.serve, args=(s, "test", False), daemon=True)
    t.start()
    import http.client
    import time
    for _ in range(50):
        try:
            c = http.client.HTTPConnection("127.0.0.1", 18765, timeout=2)
            c.request("GET", "/status")
            st = json.loads(c.getresponse().read())
            break
        except OSError:
            time.sleep(0.05)
    assert st == {"done": {}, "skipped": [], "errors": []}
    c.request("GET", "/")
    assert "VNF_j01_d20261201_eog_v40.easy.csv" in c.getresponse().read().decode()
    c.request("POST", "/quit")
    c.getresponse().read()
    t.join(5)
    assert not t.is_alive() and not calls
