import json, pytest
from pathlib import Path
from nwp_workstation import automation, jobs
from nwp_workstation.core import Recipe


def test_approval(tmp_path, monkeypatch):
    recipe = Path("examples/plains.json").resolve()
    cfg = Recipe(**json.loads(recipe.read_text()))
    monkeypatch.delenv("NWP_APPROVED_RECIPE", raising=False)
    with pytest.raises(ValueError):
        automation.launch(cfg)
    monkeypatch.setenv("NWP_APPROVED_RECIPE", str(recipe))
    monkeypatch.setenv("NWP_EXPERIMENTS", str(tmp_path))
    monkeypatch.setenv("NWP_INPUTS", str(tmp_path))
    monkeypatch.setattr(jobs, "submit", lambda *args: {"id": "a" * 32})
    with pytest.raises(ValueError):
        automation.launch(Recipe("2025-01-01T00Z", 10, 5))
    assert automation.launch(cfg)["id"] == "a" * 32
    with pytest.raises(ValueError):
        automation.launch(cfg)
    with pytest.raises(ValueError):
        automation.stop("b" * 32)
