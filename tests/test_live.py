"""live: API rows are normalised like the archive, history appends without duplicates, the log is append-only."""
import pandas as pd

from flarewatch import live

API = """latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_ti5,frp,daynight
-1.089,10.246,330.1,0.4,0.4,2026-12-04,15,N,VIIRS,n,2.0NRT,290.1,3.2,N
-1.089,10.246,330.1,0.4,0.4,2026-12-04,15,N,VIIRS,n,2.0NRT,290.1,3.2,N
-1.089,10.246,320.0,0.4,0.4,2026-12-04,1200,N20,VIIRS,n,2.0NRT,290.1,3.0,D
0.5,12.0,310.0,0.4,0.4,2026-12-04,105,1,VIIRS,n,2.0NRT,290.1,1.0,N
"""


def api_frame():
    import io
    return pd.read_csv(io.StringIO(API), dtype={"acq_time": str, "version": str})


def test_normalise_keeps_night_dedupes_and_maps_satellites():
    d = live.normalise(api_frame())
    assert len(d) == 2
    assert set(d.satellite) == {"SNPP", "N20"}
    assert set(d.acq_time) == {"0015", "0105"}
    assert set(d.pass_id) == {"2026-12-04_SNPP", "2026-12-04_N20"}


def test_split_matches_ezanga_site_and_counts_passes():
    det, passes = live.split(live.normalise(api_frame()))
    assert list(det.site_id) == [1339]          # Ezanga central facility
    assert len(passes) == 2                      # the far-away fire still marks a NOAA-20 pass


def test_append_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(live, "DET_FILE", tmp_path / "d.csv.gz")
    monkeypatch.setattr(live, "PASS_FILE", tmp_path / "p.csv.gz")
    det, passes = live.split(live.normalise(api_frame()))
    det.iloc[0:0].to_csv(live.DET_FILE, index=False)
    passes.iloc[0:0].to_csv(live.PASS_FILE, index=False)
    live.append(det, passes)
    d2, p2 = live.append(det, passes)
    assert len(d2) == 1 and len(p2) == 2


def test_log_is_append_only(tmp_path, monkeypatch):
    monkeypatch.setattr(live, "ALERTS", tmp_path)
    eps = pd.DataFrame({"unit": ["C01"], "kind": ["drop"], "start": [pd.Timestamp("2026-12-01")],
                        "end": [pd.Timestamp("2026-12-03")], "field": ["Etame"]})
    assert len(live.log_new(eps, "2026-12-03")) == 1
    longer = eps.assign(end=pd.Timestamp("2026-12-05"))     # same episode, still running
    assert len(live.log_new(longer, "2026-12-05")) == 0
    log = pd.read_csv(tmp_path / "alerts.csv")
    assert len(log) == 1 and log.logged_on.iloc[0] == "2026-12-03"


def test_empty_satellite_answer_does_not_break_matching():
    import io
    empty = pd.read_csv(io.StringIO(API.splitlines()[0] + "\n"), dtype={"acq_time": str, "version": str})
    d = pd.concat([empty.astype(object), api_frame()], ignore_index=True)
    det, passes = live.split(live.normalise(d))
    assert list(det.site_id) == [1339]
