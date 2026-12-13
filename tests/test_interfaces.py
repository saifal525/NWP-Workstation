import json, sys, asyncio
from pathlib import Path
from fastapi.testclient import TestClient
from nwp_workstation.api import create
from nwp_workstation import view
import pytest
from mcp import Client, StdioServerParameters


def test_smoke(tmp_path):
    f = tmp_path / "demo.nc"
    view.demo(f)
    with pytest.raises(FileExistsError):
        view.demo(f)
    with TestClient(create(f), base_url="http://localhost") as c:
        assert c.get("/").status_code == 200
        assert c.get("/openapi.json").json()["paths"]["/verify"]
        assert len(c.get("/capabilities").json()["times"]) == 9
        assert c.get("/map?index=9").status_code == 422
        assert c.get("/map?product=rain").content.startswith(b"\x89PNG")
        assert len(c.get("/point?lat=38&lon=-98").json()) == 9
        assert (
            c.post(
                "/plan", json=json.loads(Path("examples/nests.json").read_text())
            ).status_code
            == 200
        )
        assert (
            c.post(
                "/plan", json={}, headers={"Origin": "https://example.org"}
            ).status_code
            == 403
        )
        assert (
            c.post("/verify", json={"forecast": [3], "observed": [5]}).json()["bias_mm"]
            == -2
        )
        assert c.get("/", headers={"host": "example.org"}).status_code == 400


def test_mcp(monkeypatch):
    monkeypatch.delenv("NWP_APPROVED_RECIPE", raising=False)
    monkeypatch.delenv("NWP_ONLINE", raising=False)

    async def exercise():
        async with Client(
            StdioServerParameters(
                command=sys.executable, args=["-m", "nwp_workstation.cli", "mcp"]
            )
        ) as c:
            tools = await c.list_tools()
            assert {t.name for t in tools.tools} == {
                "nwp_workspace_plan",
                "nwp_run_advice",
                "nwp_run_metadata",
                "nwp_open_run",
                "list_weather_products",
                "inspect_forecast_location",
                "generate_point_chart",
                "compare_rain",
                "fit_domain",
                "generate_weather_map",
                "atmospheric_profile",
                "extract_point_forecast",
                "list_capabilities",
                "generate_namelists",
                "list_jobs",
                "diagnose_wrf_failure",
                "experiment_report",
                "compare_experiments",
                "domain_outline",
                "plan_wrf",
                "verify_precipitation",
                "job_status",
                "get_system_capabilities",
            }
            result = await c.call_tool(
                "plan_wrf",
                {"config": json.loads(Path("examples/nests.json").read_text())},
            )
            assert "9000" in str(result)
            assert "bias_mm" in str(
                await c.call_tool(
                    "verify_precipitation",
                    {"samples": {"forecast": [2], "observed": [3]}},
                )
            )

    asyncio.run(exercise())
