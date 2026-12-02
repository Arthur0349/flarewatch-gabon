"""analysis/osm_candidates: tag filter, OSM file reading and distance join (no network)."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location("osm", Path(__file__).resolve().parents[1] / "analysis" / "osm_candidates.py")
osm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(osm)

XML = """<?xml version='1.0' encoding='UTF-8'?>
<osm version="0.6">
  <node id="1" lat="-1.958" lon="9.874" version="1"><tag k="man_made" v="petroleum_well"/><tag k="operator" v="Assala"/></node>
  <node id="2" lat="-1.960" lon="9.878" version="1"/>
  <node id="3" lat="-1.962" lon="9.882" version="1"/>
  <node id="4" lat="-1.000" lon="9.000" version="1"><tag k="man_made" v="works"/></node>
  <node id="5" lat="-1.958" lon="9.875" version="1"><tag k="shop" v="bakery"/><tag k="name" v="Boulangerie"/></node>
  <way id="10" version="1"><nd ref="2"/><nd ref="3"/><tag k="landuse" v="industrial"/><tag k="name" v="Centre Rabi"/></way>
</osm>"""


def test_keep_filters_tags():
    assert osm.keep({"man_made": "petroleum_well"})
    assert osm.keep({"landuse": "industrial", "name": "X"}) and not osm.keep({"landuse": "industrial"})
    assert osm.keep({"operator": "Perenco Gabon"})
    assert not osm.keep({"name": "Boulangerie", "shop": "bakery"})


def test_read_and_join(tmp_path):
    pytest.importorskip("osmium")
    f = tmp_path / "t.osm"
    f.write_text(XML)
    feats = osm.read_pbf(f)
    assert sorted(feats.osm_id) == ["node/1", "node/4", "way/10"]
    sites = pd.DataFrame({"site_id": [1354], "complex": ["C03"], "lat": [-1.958], "lon": [9.874], "bcm_total": [0.76]})
    d = osm.near(sites, feats, radius_km=3)
    assert sorted(d.osm_id) == ["node/1", "way/10"]
    assert d.dist_km.max() < 1.0
