import pytest
from nwp_workstation.core import Recipe
from nwp_workstation.view import moisture
from nwp_workstation.domain import preview
from nwp_workstation.wrf import namelists


@pytest.mark.parametrize(
    "lat,projection",
    [
        (0, "mercator"),
        (19, "mercator"),
        (-23, "lambert"),
        (45, "lambert"),
        (80, "polar"),
        (-65, "polar"),
    ],
)
def test_projection(lat, projection):
    r = Recipe("2026-12-04T12Z", lat, 179, [27000, 9000])
    assert r.plan()["projection"] == projection
    assert projection in namelists(r, "geography")["namelist.wps"]
    assert len(preview(r)["features"]) == 2


def test_invalid_ratios():
    with pytest.raises(ValueError, match="3:1"):
        Recipe("2026-12-04T12Z", 10, 12, [1000, 1000, 1000]).plan()


def test_moisture():
    metpy = pytest.importorskip("metpy.calc")
    from metpy.units import units

    for p, q, t in [(100000, 0.012, 25), (93000, 0.007, 10), (85000, 0.003, 0)]:
        td = metpy.dewpoint(metpy.vapor_pressure(p * units.Pa, q * units.dimensionless))
        rh = metpy.relative_humidity_from_mixing_ratio(
            p * units.Pa, t * units.degC, q * units.dimensionless
        )
        assert moisture(q, p) == pytest.approx(td.m, abs=0.03)
        assert moisture(q, p, t) == pytest.approx(100 * rh.m, abs=0.3)
