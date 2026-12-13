"""Portable checks for the desktop setup. No privilege, network or compiler needed."""

from types import SimpleNamespace
import hashlib
import io
import pytest
import solver_setup as s
import forecast_setup as ui


@pytest.fixture
def managed(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "BASE", tmp_path)
    monkeypatch.setattr(s, "BUILD", tmp_path / "engine")
    monkeypatch.setattr(ui, "PREFS", tmp_path / "prefs.json")
    monkeypatch.setattr(ui, "load_installations", lambda: None)
    monkeypatch.setattr(ui, "ready", lambda: True)
    monkeypatch.setattr(s, "supported", lambda: False)
    for k in s.PROBES:
        monkeypatch.delenv(k, raising=False)
    return tmp_path


def populate():
    for key, path in s.paths().items():
        for name in s.PROBES[key]:
            target = path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"fake")
            target.chmod(0o700)


def test_setup_requires_explicit_consent(monkeypatch):
    monkeypatch.setattr(s, "install", lambda notify: pytest.fail("No permission"))
    for form in (
        {},
        {"mode": ["install"]},
        {"mode": ["install"], "consent": ["no"]},
        {"mode": ["other"]},
    ):
        with pytest.raises(ValueError):
            ui.prepare(form, print)


def test_saved_paths_and_partial_install(managed, monkeypatch):
    assert ui.available() == {}
    populate()
    paths = ui.available()
    assert len(paths) == 3
    monkeypatch.setattr(s.shutil, "which", lambda x: "mpirun")
    form = {k: [v] for k, v in paths.items()}
    assert ui.prepare(dict(form, mode=["existing"], save=["yes"]), print) == paths
    assert ui.PREFS.is_file()
    (s.paths()["WPS_ROOT"] / "ungrib.exe").unlink()
    assert "WPS_ROOT" not in ui.available()
    with pytest.raises(ValueError, match="ungrib.exe"):
        ui.prepare(dict(form, mode=["existing"]), print)


def test_reuse_avoids_network_and_compilation(managed, monkeypatch):
    populate()
    monkeypatch.setattr(s, "download", lambda *a: pytest.fail("Network unexpected"))
    monkeypatch.setattr(
        s.subprocess, "run", lambda *a, **k: pytest.fail("Build unexpected")
    )
    # Validate the selected folders before an operator reopens a workstation.
    monkeypatch.setattr(s.shutil, "which", lambda x: "mpirun")
    assert (
        ui.prepare(
            dict(mode=["existing"], **{k: [v] for k, v in ui.available().items()}),
            print,
        )
        == ui.available()
    )


@pytest.mark.parametrize("body", [b"test", b"bad!", b"longer", b"x"])
def test_download_integrity(managed, monkeypatch, body):
    class Stream(io.BytesIO):
        def geturl(self):
            return "https://example.org/archive"

    expected = hashlib.sha256(b"test").hexdigest()
    monkeypatch.setitem(s.SOURCES, "item", ("https://example.org", 4, expected))
    monkeypatch.setattr(s.urllib.request, "urlopen", lambda *a, **kw: Stream(body))
    if body != b"test":
        with pytest.raises(ValueError):
            s.download("item", print)
        assert not list(managed.iterdir())
        return
    archive = s.download("item", print)
    monkeypatch.setattr(
        s.urllib.request, "urlopen", lambda *a, **k: pytest.fail("cache missed")
    )
    assert s.download("item", print) == archive
    archive.write_bytes(b"FAIL")
    with pytest.raises(ValueError, match="verification"):
        s.download("item", print)


def test_archiver_patch_is_specific(tmp_path):
    make = tmp_path / "Makefile"
    make.write_text("unexpected")
    with pytest.raises(ValueError):
        s.enable_archiver(tmp_path)
    assert make.read_text() == "unexpected"
    make.write_text(
        'AR="INTERNAL_BUILD_ERROR_SHOULD_NOT_NEED_AR" diffwrf ;\n' * 2 + "other\n"
    )
    s.enable_archiver(tmp_path)
    assert make.read_text() == 'AR="ar" diffwrf ;\n' * 2 + "other\n"


def test_unqualified_system_fails_closed(managed):
    with pytest.raises(ValueError, match="Ubuntu"):
        s.install(print)


def test_scoped_package_commands(monkeypatch):
    checks = iter([["gfortran"], []])
    monkeypatch.setattr(s, "missing", lambda p: next(checks))
    monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu-24.04")
    monkeypatch.setattr(s.shutil, "which", lambda x: x)
    commands = []
    monkeypatch.setattr(s.subprocess, "run", lambda args, **k: commands.append(args))
    s.dependencies(["gfortran"], print)
    assert len(commands) == 2
    assert commands[0][-1] == "update"
    assert commands[1][-1] == "gfortran" and "--no-remove" in commands[1]
    assert all("bash" not in cmd and "/usr/bin/apt-get" in cmd for cmd in commands)


def test_no_reinstallation(monkeypatch):
    monkeypatch.setattr(s, "missing", lambda p: [])
    monkeypatch.setattr(
        s.subprocess, "run", lambda *a, **k: pytest.fail("unexpected package changes")
    )
    s.dependencies(s.PACKAGES, print)


def test_disk_guard_before_install(managed, monkeypatch):
    pytest.importorskip("fcntl")
    monkeypatch.setattr(s, "supported", lambda: True)
    monkeypatch.setattr(s.os, "geteuid", lambda: 1000)
    monkeypatch.setattr(s.shutil, "disk_usage", lambda path: SimpleNamespace(free=0))
    monkeypatch.setattr(s, "dependencies", lambda *a: pytest.fail("no free space"))
    with pytest.raises(ValueError, match="52 GiB"):
        s.install(print)


def test_cli_discovers_wizard_paths_without_overriding_operator(managed, monkeypatch):
    import os
    from pathlib import Path
    from nwp_workstation.core import load_installations
    import json

    config = managed / ".config/nwp-workstation"
    config.mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: managed)
    (config / "forecast.json").write_text(
        json.dumps(
            {"WRF_ROOT": str(managed), "WPS_ROOT": "relative", "WPS_GEOG": str(managed)}
        )
    )
    monkeypatch.setenv("WPS_GEOG", str(managed / "manual"))
    monkeypatch.setenv("WRF_ROOT", "temp")
    monkeypatch.delenv("WRF_ROOT")
    load_installations()
    assert os.environ["WRF_ROOT"] == str(managed)
    assert "WPS_ROOT" not in os.environ
    assert os.environ["WPS_GEOG"] == str(managed / "manual")
