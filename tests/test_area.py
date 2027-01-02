"""flarewatch.area: Gabon's land and waters, and the foreign flares it keeps out of field signals."""
import numpy as np

from flarewatch import area, vnf


def test_known_points_fall_on_the_right_side():
    gabon = {"BW Adolo (Dussafu)": (-4.244, 10.818), "M'Bya (C01)": (-3.861, 10.948), "Lucina (C20)": (-3.68, 10.74),
             "Etame (C25)": (-3.755, 10.528),
             "Port-Gentil offshore (C07)": (-0.89, 8.66), "Libreville": (0.39, 9.45), "Ezanga": (-1.2, 10.2)}
    foreign = {"Congo platform (N6)": (-4.4157, 11.0367), "Kouilou, Congo (N11)": (-4.487, 12.057),
               "Equatorial Guinea offshore (N10)": (1.494, 9.407), "Rio Muni land": (1.6, 10.0)}
    for pts, want in ((gabon, True), (foreign, False)):
        got = area.in_gabon([p[0] for p in pts.values()], [p[1] for p in pts.values()])
        assert (got == want).all(), dict(zip(pts, got))


def test_every_catalog_site_is_in_gabon():
    s = vnf.all_sites()
    assert area.in_gabon(s.lat, s.lon).all()


def test_scalar_input_works():
    assert area.in_gabon(-1.2, 10.2).tolist() == [True]
    assert isinstance(area.in_gabon(np.array([-1.2]), np.array([10.2])), np.ndarray)
