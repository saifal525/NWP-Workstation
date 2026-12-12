"""Pair independent WRF integrations at exact UTC time boundaries."""

from datetime import datetime, timedelta
from . import workflows, view
import numpy as np


def interval(frames, valid, hours):
    if not 1 <= hours <= 72:
        raise ValueError("Specify 1–72 hours")
    end = datetime.strptime(valid, "%Y-%m-%d_%H:%M:%S")
    start = (end - timedelta(hours=hours)).strftime("%Y-%m-%d_%H:%M:%S")
    timeline = {f[2]: f for f in frames}
    if start not in timeline or valid not in timeline:
        raise ValueError("Both exact valid-time endpoints are required")
    x, y, b = view.field(timeline[valid], "rain")
    x0, y0, a = view.field(timeline[start], "rain")
    if not np.allclose(x, x0) or not np.allclose(y, y0):
        raise ValueError("Moving grids require remapping")
    if not np.isfinite(b - a).all() or np.any(b - a < -0.001):
        raise ValueError("Missing or reset accumulators")
    return x, y, np.maximum(0, b - a)


def rain_pair(left, right, valid, hours=3, domain=1):
    x, y, a = interval(workflows.output_frames(left, domain), valid, hours)
    u, v, b = interval(workflows.output_frames(right, domain), valid, hours)
    if (
        x.shape != u.shape
        or not np.allclose(x, u, rtol=0, atol=0.0001)
        or not np.allclose(y, v, rtol=0, atol=0.0001)
    ):
        raise ValueError("Select matching grids")
    return dict(
        utc=valid,
        hours=hours,
        domain=domain,
        cell_count=a.size,
        mean_left_mm=float(a.mean()),
        mean_right_mm=float(b.mean()),
        mean_difference_mm=float((a - b).mean()),
        rms_difference_mm=float(np.sqrt(((a - b) ** 2).mean())),
        method="Left minus right on common grid cells, no area weighting. Model agreement only.",
    )
