"""Optional operator-run GFS qualification. Run from repository with PYTHONPATH=."""

from nwp_workstation import jobs, view
from nwp_workstation.core import Recipe
from pathlib import Path
import json, sys, time, numpy as np

if __name__ == "__main__":
    r = Recipe(**json.loads(Path(sys.argv[1]).read_text()))
    key = jobs.submit(r, sys.argv[2])["id"]
    print(key, flush=True)
    while (s := jobs.status(key))["status"] in ("running", "queued"):
        time.sleep(2)
    assert s["status"] == "complete", s
    d = jobs.folder(key)
    for domain in range(1, len(r.spacing) + 1):
        frames = [view.timeline(f)[0] for f in sorted(d.glob(f"wrfout_d{domain:02}_*"))]
        assert len(frames) == r.plan()["estimates"]["frames_per_domain"]
        for product in ("temperature", "rain"):
            for frame in frames:
                assert frame[2] == frame[0].name[-19:]
                x, y, a = view.field(frame, product)
                assert a.shape == (r.ny - 1, r.nx - 1) and np.isfinite(a).all()
                assert a.min() >= (-100 if product == "temperature" else -0.001)
            (d / f"{product}-{domain}.png").write_bytes(
                view.render(frames[-1], product)
            )
            print(domain, product, len(frames), a.min(), a.max(), flush=True)
