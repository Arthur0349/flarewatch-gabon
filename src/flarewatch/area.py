"""Is a point in Gabon (land or Gabonese waters)? Used to drop foreign flares that fall inside the region box.

The box in config/settings.yaml also covers offshore Equatorial Guinea (Ceiba / Okume area, about 1.4-1.5 N),
onshore Congo-Brazzaville (Kouilou) and a large Congo platform near 4.42 S, 11.04 E: all three are regular
Nightfire sources and none is Gabonese. data/reference/gabon_area.json holds simplified Natural Earth land
polygons (public domain) and two rules for the sea:
  - north of 1.0 N (the Gabon-Equatorial Guinea coastal border) the sea is not Gabon's;
  - south of the Gabon-Congo coastal border point, only the sea west of a line running SSW from it is.
Both rules approximate maritime boundaries that are not drawn in public data we can use; near Dussafu they
leave about 15 km of margin on each side. Land is read from the polygons, so onshore Congo and Equatorial
Guinea are excluded exactly, at about 300 m precision.
"""
import json
from functools import lru_cache

import numpy as np

from .config import DATA

FILE = DATA / "reference" / "gabon_area.json"


@lru_cache(maxsize=1)
def _area() -> dict:
    return json.loads(FILE.read_text())


def _in_rings(lat, lon, rings) -> np.ndarray:
    """Even-odd ray casting: True where (lat, lon) is inside any of the rings ([[lon, lat], ...])."""
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    inside = np.zeros(lat.shape, bool)
    for ring in rings:
        r = np.asarray(ring, float)
        x1, y1 = r[:-1, 0], r[:-1, 1]
        x2, y2 = r[1:, 0], r[1:, 1]
        hit = np.zeros(lat.shape, bool)
        for a, b, c, d in zip(x1, y1, x2, y2):
            crosses = (b > lat) != (d > lat)
            with np.errstate(divide="ignore", invalid="ignore"):
                xcross = a + (lat - b) * (c - a) / (d - b)
            hit ^= crosses & (lon < xcross)
        inside |= hit
    return inside


def on_land(lat, lon, country: str) -> np.ndarray:
    return _in_rings(lat, lon, _area()["land"][country])


def in_gabon(lat, lon) -> np.ndarray:
    """True for points on Gabon's land or in its waters, by the rules in the module docstring."""
    a = _area()
    lat, lon = np.atleast_1d(np.asarray(lat, float)), np.atleast_1d(np.asarray(lon, float))
    gab = on_land(lat, lon, "GAB")
    other = np.zeros(lat.shape, bool)
    for c in a["land"]:
        if c != "GAB":
            other |= on_land(lat, lon, c)
    sea = ~gab & ~other
    r = a["sea_rules"]
    s = r["south_line"]
    th = np.radians(s["bearing_deg"])
    dx, dy = np.sin(th), np.cos(th)                       # direction of the line, (lon, lat)
    vx, vy = lon - s["lon"], lat - s["lat"]
    west_of_line = (dx * vy - dy * vx) < 0                # left of a line heading SSW is its west side
    south_ok = (lat >= s["lat"]) | west_of_line
    return gab | (sea & (lat <= r["north_lat"]) & south_ok)
