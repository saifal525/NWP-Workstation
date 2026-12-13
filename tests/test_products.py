import numpy as np
import pytest
from fastapi.testclient import TestClient
from nwp_workstation import products as p, practice, charts, api


@pytest.fixture(scope="module")
def frames(tmp_path_factory):
    path = tmp_path_factory.mktemp("teaching") / "practice.nc"
    practice.create(path)
    return p.view.timeline(path)


def test_warm_layers():
    t = np.array([[1, 1, -1, 2], [0, -1, -2, np.nan], [0, 1, -3, -2], [-1, -1, -4, -4]])
    hi, lo = p.freezing(t, np.broadcast_to(np.arange(4)[:, None] * 100, t.shape))
    np.testing.assert_allclose(hi, [100, 250, np.nan, np.nan])
    np.testing.assert_allclose(lo, [100, 50, np.nan, np.nan])


def test_adjacent_winds():
    z = np.array([0.0, 1000.0, 2000.0])[:, None, None]
    assert p.interpolate(z, z * 2, 1500).item() == 3000
    assert np.isnan(p.interpolate(z, z, 6000)).all()
    assert p.rotation(3, 5, 0, 1) == (-5, 3)


@pytest.mark.parametrize("k,h", p.SHEAR.items())
def test_vector_shear(frames, k, h):
    from metpy.calc import bulk_shear
    from metpy.units import units

    # Synthetic wind increments are linear in mass-level height, at the final cell there is no horizontal staggering correction.
    u, v = bulk_shear(
        np.array([1000, 900, 800, 450]) * units.hPa,
        np.array([0, 3, 4.5, 18]) * units("m/s"),
        np.array([0, 1.5, 2.25, 9]) * units("m/s"),
        height=np.array([10, 1000, 1500, 6000]) * units.m,
        bottom=10 * units.m,
        depth=(h - 10) * units.m,
    )
    assert p.layer(frames, 5, k)[2][-1, -1] == pytest.approx(
        np.hypot(u, v).to("knots").m, abs=0.002
    )


def test_metadata_and_probe(frames):
    with TestClient(api.create(frames[0][0]), base_url="http://localhost") as c:
        assert c.get("/viewer.js").status_code == 200
        assert c.get("/products").json()["visibility"]["missing"]
        assert c.get("/probe?product=basic&x=-1&y=1").status_code == 422
        assert c.get("/plan.png?product=garbage").status_code == 422
        r = c.get("/plan.png?product=basic&index=5")
        assert r.content.startswith(b"\x89PNG") and r.headers["x-grid"]
        row = c.get("/probe?product=basic&index=5&x=40&y=32").json()
        assert row["y"] == 32
        amount = p.view.field(frames[5], "rain")[2] - p.view.field(frames[2], "rain")[2]
        assert next(iter(row["values"].values())) == pytest.approx(amount[32, 40])
        assert p.increment(frames, 1, 0, 3) is None
        assert c.get("/chart.png?kind=meteogram&lat=38&lon=-98").status_code == 200


@pytest.mark.parametrize(
    "k",
    [
        "fog",
        "upper500",
        "front925",
        "freezing",
        "pw",
        "reflectivity",
        "trail",
        "tracks",
    ],
)
def test_fields(frames, k):
    a = p.layer(frames, 5, k)[2]
    assert a.shape == (65, 81)
    assert np.isfinite(a).any()


@pytest.mark.parametrize("kind", ["surface", "mixed", "unstable"])
def test_parcels(frames, kind):
    assert charts.plot(frames, 5, 38, -98, "tephigram", parcel=kind).startswith(
        b"\x89PNG"
    )


def test_section(frames):
    assert charts.plot(frames, 5, 38, -98, "time-section").startswith(b"\x89PNG")


def test_input_limits(frames):
    with pytest.raises(ValueError):
        p.probe(frames, 5, "basic", 91, 0)
    with pytest.raises(ValueError):
        charts.plot(frames, 1, 38, -98, "tephigram", temperature=15, dewpoint=20)


def test_hybrid_column():
    fields = {
        "MU": np.array([[0]]),
        "MUB": np.array([[90000]]),
        "DNW": np.array([-0.4, -0.6]),
        "C1H": np.array([1.2, 0.8]),
        "C2H": np.array([-6000, 0]),
        "QVAPOR": np.array([0.01, 0.001])[:, None, None],
    }
    assert p.water(fields.get, set(fields)).item() == pytest.approx(
        (0.4 * 102000 * 0.01 + 0.6 * 72000 * 0.001) / 9.81
    )


def test_single_particle_reflectivity():
    fields = {key: np.zeros((1, 1, 1)) for key in p.DBZ.split()}
    fields["PB"][:] = 100000
    fields["QRAIN"][:] = 0.0001
    # Compare against quadrature of the exponential raindrop distribution.
    from scipy.integrate import quad

    content = 1e-4 * 100000 / (287.05 * 300)
    slope = (np.pi * 1000 * 8e6 / content) ** 0.25
    ze = quad(
        lambda diameter: 8e6 * np.exp(-slope * diameter) * (1000 * diameter) ** 6,
        0,
        0.04,
    )[0]
    result, _ = p.refl(fields.get, fields)
    assert result.item() == pytest.approx(10 * np.log10(ze), abs=0.001)


def test_native_reflectivity_and_cloud(frames):
    a = p.layer(frames, 5, "reflectivity")[2]
    with p.nc.Dataset(frames[5][0]) as ds:
        np.testing.assert_allclose(a, ds["REFL_10CM"][5].max(axis=0))
    assert p.layer(frames, 5, "low")[2].max() <= 100


def test_map_parcel_and_probe(frames):
    a = p.layer(frames, 5, "combined")[2]
    assert a.shape == (65, 81) and np.isfinite(a).any()
    r = p.probe(frames, 5, "combined", 38.5, -98.5)
    assert r["distance_km"] == pytest.approx(0, abs=0.001)
    assert "Peak · dBZ" in r["values"]
    assert "nearest sample" in r["method"]
