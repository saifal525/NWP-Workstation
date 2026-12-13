import io
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from nwp_workstation import assistant, automation, forecast, view, planning
from nwp_workstation.api import create
from nwp_workstation.core import Recipe

CONFIG = json.loads(Path("examples/nests.json").read_text())


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("NWP_EXPERIMENTS", str(tmp_path))
    monkeypatch.delenv("NWP_GFS_CACHE", raising=False)
    f = tmp_path / "sample.nc"
    view.demo(f)
    with TestClient(
        create(f, session="test-session"), base_url="http://localhost"
    ) as c:
        yield c


def test_review_is_exact_and_single_use(client, monkeypatch):
    submitted = []
    monkeypatch.setattr(forecast, "review", lambda r: dict(budget_mib=1200))
    monkeypatch.setattr(
        forecast, "launch", lambda r, b: submitted.append((r, b)) or {"id": "example"}
    )
    token = client.post("/forecast/review", json=CONFIG).json()["ticket"]

    def post(session):
        return client.post(
            "/forecast/start",
            json={"ticket": token, "config": {"hours": 24}},
            headers={"x-nwp-session": session},
        )

    assert post("other").status_code == 403
    assert post("test-session").status_code == 202
    assert post("test-session").status_code == 422
    assert submitted == [(Recipe(**CONFIG), 1200)]


def test_review_expires(tmp_path, monkeypatch):
    import time

    f = tmp_path / "a.nc"
    view.demo(f)
    clock = [100]
    monkeypatch.setattr(forecast, "review", lambda r: dict(budget_mib=0))
    with monkeypatch.context() as m:
        m.setattr(time, "monotonic", lambda: clock[0])
        app = create(f, session="local")
    with TestClient(app, base_url="http://localhost") as c:
        token = c.post("/forecast/review", json=CONFIG).json()["ticket"]
        clock[0] += 601
        assert (
            c.post(
                "/forecast/start",
                json={"ticket": token},
                headers={"x-nwp-session": "local"},
            ).status_code
            == 422
        )


def test_scope_and_domains(client, tmp_path):
    key = "a" * 32
    d = tmp_path / key
    d.mkdir()
    name = "wrfout_d02_example"
    view.demo(d / name)
    state = dict(id=key, status="complete", outputs=[name])
    (d / "status.json").write_text(json.dumps(state))
    result = client.get(f"/jobs/{key}/outputs").json()["domains"]
    assert [row["domain"] for row in result] == [2]
    q = f"?run={key}&domain=2"
    assert client.get("/map" + q).content.startswith(b"\x89PNG")
    assert client.get("/map?run=unknown").status_code == 422
    assert client.get("/map?run=" + key).status_code == 422
    assert client.get("/map").status_code == 200
    assert client.get("/products" + q).is_success


def test_inputs_and_budgets(client, monkeypatch):
    r = Recipe(**CONFIG)
    monkeypatch.setattr(forecast.wrf, "preflight", lambda *a: None)
    monkeypatch.setattr(
        planning, "availability", lambda r: dict(state="listed", bytes=2048 * 2**20)
    )
    monkeypatch.setenv("NWP_DOWNLOAD_MIB", "1900")
    with pytest.raises(ValueError, match="Reduce duration"):
        forecast.review(r)
    monkeypatch.setattr(planning, "availability", lambda r: dict(state="missing"))
    with pytest.raises(ValueError, match="unavailable"):
        forecast.review(r)
    with pytest.raises(ValueError, match="Inputs changed"):
        forecast.launch(r, 0)
    monkeypatch.setattr(forecast, "inventory", lambda r: dict(missing=[]))
    assert forecast.review(r)["budget_mib"] == 0


def test_approved_download(client, tmp_path, monkeypatch):
    path = tmp_path / "approved.json"
    path.write_text(json.dumps(CONFIG))
    monkeypatch.setenv("NWP_APPROVED_RECIPE", str(path))
    monkeypatch.delenv("NWP_INPUTS", raising=False)
    monkeypatch.setenv("NWP_APPROVED_DOWNLOAD_MIB", "500")
    monkeypatch.setattr(forecast, "review", lambda r: dict(budget_mib=501))
    with pytest.raises(ValueError, match="operator download cap"):
        automation.launch(Recipe(**CONFIG))
    with pytest.raises(ValueError, match="already spent"):
        automation.launch(Recipe(**CONFIG))


def test_local_draft(client, monkeypatch):
    monkeypatch.setenv("NWP_AI_KEY", "private")
    data = {k: CONFIG[k] for k in ("start", "lat", "lon", "hours", "spacing")}

    class Stub:
        def open(self, req, timeout):
            assert req.full_url == "http://127.0.0.1:1234/v1/chat/completions"
            assert not req.has_header("Authorization")
            assert json.loads(req.data)["response_format"]["type"] == "json_schema"
            return io.BytesIO(
                json.dumps(
                    dict(
                        choices=[
                            dict(
                                message=dict(
                                    content="```json\n" + json.dumps(data) + "\n```"
                                )
                            )
                        ]
                    )
                ).encode()
            )

    monkeypatch.setattr(assistant.urllib.request, "build_opener", lambda *a: Stub())
    body = dict(port=1234, model="test", question="forecast")
    assert (
        client.post("/suggest", json=body).json()["recipe"]["spacing"]
        == CONFIG["spacing"]
    )
    data["start"] = "2026-12-04T12"
    assert client.post("/suggest", json=body).status_code == 422
    assert client.post("/suggest", json=dict(body, port=80)).status_code == 422


def test_busy_solver_before_submission(client, tmp_path):
    fcntl = pytest.importorskip("fcntl")
    with (tmp_path / ".solver.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        recipe = Recipe(**CONFIG)
        with pytest.raises(ValueError, match="already running"):
            forecast.review(recipe)
        with pytest.raises(ValueError, match="already running"):
            forecast.launch(recipe, 0)
