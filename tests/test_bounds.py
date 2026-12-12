from nwp_workstation.core import Recipe
from nwp_workstation.planning import from_bounds
from nwp_workstation import comparison
import pytest, numpy as np


def test_dateline():
    p = from_bounds(Recipe("2026-12-04T12Z", 0, 0, [27000, 9000]), 176, -2, -175, 4)
    assert p["recipe"]["lon"] == -179.5
    assert p["projection"] == "mercator"
    assert (p["recipe"]["nx"] - 1) % 3 == 0


def test_rain(monkeypatch):
    frames = [
        (None, i, "2026-12-04_" + str(h) + ":00:00") for i, h in enumerate((12, 15))
    ]
    x = np.zeros((2, 3))
    monkeypatch.setattr(comparison.view, "field", lambda f, k: (x, x, x + f[1] * 2))
    assert comparison.interval(frames, frames[-1][2], 3)[2].mean() == 2
    with pytest.raises(ValueError):
        comparison.interval(frames, frames[-1][2], 2)
    monkeypatch.setattr(comparison.view, "field", lambda f, k: (x, x, x - f[1] * 2))
    with pytest.raises(ValueError):
        comparison.interval(frames, frames[-1][2], 3)
