from nwp_workstation.core import Recipe, scores
from nwp_workstation.wrf import namelists
from nwp_workstation import jobs
import json, pytest, f90nml, sys, subprocess
from pathlib import Path

example = json.loads(Path("examples/plains.json").read_text())


@pytest.mark.parametrize(
    "spacing",
    [[27000], [27000, 9000, 3000], [9000, 3000, 1000], [12000, 4000], [3000, 1000]],
)
def test_alignment(spacing):
    r = Recipe(**{**example, "spacing": spacing})
    grids = r.plan()["grids"]
    for g in grids:
        assert 900 % g["dt"] == 0
        if g["id"] > 1:
            assert g["dt"] * 3 == grids[g["id"] - 2]["dt"]
            assert g["i"] + (r.nx - 1) / 3 <= r.nx - 10
    wps, wrf = map(f90nml.reads, namelists(r, "/geo").values())
    assert wps["share"]["max_dom"] == wrf["domains"]["max_dom"] == len(spacing)
    for k in ("i_parent_start", "j_parent_start", "e_we", "e_sn", "parent_grid_ratio"):
        assert wps["geogrid"][k] == wrf["domains"][k]


@pytest.mark.parametrize(
    "changes",
    [
        dict(spacing=[9000, 4000]),
        dict(nx=60, spacing=[9000, 3000]),
        dict(start="2026-02-30T00Z"),
        dict(lon=181),
        dict(hours=5),
        dict(ranks=9),
        dict(lat=float("nan")),
        dict(nx=True),
        dict(spacing=[1000, 3000]),
        dict(output_minutes=0),
    ],
)
def test_refuse(changes):
    with pytest.raises(ValueError):
        Recipe(**{**example, **changes}).plan()


def test_scores():
    s = scores(**json.loads(Path("examples/rain.json").read_text()))
    assert (
        s["bias_mm"] == 0.5
        and s["mae_mm"] == 1
        and s["rmse_mm"] == pytest.approx(1.5**0.5)
    )
    assert s["pod"] == s["far"] == 0.5 and s["csi"] == 1 / 3
    assert scores([0], [0])["csi"] is None
    with pytest.raises(ValueError):
        scores([-1], [0])


def test_jobs(tmp_path, monkeypatch):
    monkeypatch.setenv("NWP_EXPERIMENTS", str(tmp_path))
    k = "a" * 32
    d = tmp_path / k
    d.mkdir()
    (d / "status.json").write_text('{"status":"running"}')
    assert jobs.listing() == [jobs.status(k)]
    jobs.cancel(k)
    assert (d / "cancel").exists()
    with pytest.raises(ValueError):
        jobs.cancel("../")


def test_cli():
    cmd = [sys.executable, "-m", "nwp_workstation.cli"]
    assert "cores" in json.loads(subprocess.check_output(cmd + ["doctor"]))
    assert (
        json.loads(subprocess.check_output(cmd + ["plan", "examples/plains.json"]))[
            "grids"
        ][0]["dt"]
        == 100
    )
