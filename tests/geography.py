"""Optional real geogrid and spherical projection regression, no forcing required."""

import os, tempfile, subprocess
from pathlib import Path
from nwp_workstation.core import Recipe, load_installations
from nwp_workstation.wrf import namelists
from nwp_workstation.domain import preview
import netCDF4 as nc
import numpy as np


def ensure_grid(lat, lon):
    r = Recipe("2026-12-04T12Z", lat, lon, [27000, 9000])
    wps = Path(os.environ["WPS_ROOT"])
    geo = Path(os.environ["WPS_GEOG"])
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp)
        (p / "geogrid").mkdir()
        (p / "geogrid/GEOGRID.TBL").symlink_to(
            (wps / "geogrid/GEOGRID.TBL.ARW").resolve(strict=True)
        )
        (p / "namelist.wps").write_text(namelists(r, geo)["namelist.wps"])
        subprocess.run(
            [str(wps / "geogrid.exe")],
            cwd=p,
            check=True,
            timeout=600,
            stdout=subprocess.DEVNULL,
        )
        for i, f in enumerate(preview(r)["features"], 1):
            with nc.Dataset(p / f"geo_em.d{i:02}.nc") as dataset:
                y, x = dataset["XLAT_M"][0], dataset["XLONG_M"][0]
                assert np.isfinite(dataset["HGT_M"][0]).all()
                diff = (x - lon + 180) % 360 - 180
                dx = r.spacing[i - 1]
                distance = np.hypot(
                    (np.mean(y[29:31, 29:31]) - lat) * 111000,
                    np.mean(diff[29:31, 29:31]) * 111000 * np.cos(np.radians(lat)),
                )
                print(
                    r.map_projection(),
                    lat,
                    lon,
                    i,
                    round(float(distance), 2),
                    "m center offset",
                )
                assert distance < dx * 2
                sx, sy = f["geometry"]["coordinates"][0][0]
                distance = np.hypot(
                    (y[0, 0] - sy) * 111000,
                    ((x[0, 0] - sx + 180) % 360 - 180)
                    * 111000
                    * np.cos(np.radians(lat)),
                )
                assert distance < dx * 2.5


if __name__ == "__main__":
    load_installations()
    for point in [(0, 179), (-34, 149), (70, 20), (-60, -68)]:
        ensure_grid(*point)
