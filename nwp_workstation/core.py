"""Validated, dry-run first experiment recipes. Distances in metres, times UTC."""

from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
import os, shutil, platform, math, json
from pathlib import Path


@dataclass(frozen=True)
class Recipe:
    start: str
    lat: float
    lon: float
    spacing: tuple = (27000,)
    nx: int = 61
    ny: int = 61
    levels: int = 40
    hours: int = 6
    interval: int = 6
    output_minutes: int = 60
    ranks: int = 2
    cu: int = 1
    microphysics: int = 6
    feedback: int = 0

    projection: str = "auto"

    def map_projection(self):
        if self.projection != "auto":
            return self.projection
        return (
            "mercator"
            if abs(self.lat) < 20
            else "polar"
            if abs(self.lat) >= 60
            else "lambert"
        )

    def plan(self):
        if not isinstance(self.start, str):
            raise ValueError("Expected UTC cycle string")
        start = datetime.strptime(self.start, "%Y-%m-%dT%HZ").replace(
            tzinfo=timezone.utc
        )
        if self.start != start.strftime("%Y-%m-%dT%HZ") or start.hour % 6:
            raise ValueError("Use a GFS cycle YYYY-MM-DDTHHZ at 00, 06, 12 or 18 UTC")
        if not all(
            type(x) in (int, float) and math.isfinite(x) for x in (self.lat, self.lon)
        ) or not (abs(self.lat) < 90 and -180 <= self.lon <= 180):
            raise ValueError(
                "Use a latitude between the poles and longitude ±180 degrees"
            )
        if (
            not isinstance(self.spacing, (list, tuple))
            or not 1 <= len(self.spacing) <= 3
        ):
            raise ValueError("Provide one to three spacings in metres")
        if any(
            type(v) != int
            for k, v in asdict(self).items()
            if k not in ("start", "lat", "lon", "spacing", "projection")
        ) or any(
            type(x) != int or not 1000 <= x <= 36000 or x % 1000 for x in self.spacing
        ):
            raise ValueError(
                "Integer configuration and whole kilometres from 1 to 36 required"
            )
        if not (
            51 <= self.nx <= 401
            and 51 <= self.ny <= 401
            and 35 <= self.levels <= 80
            and 1 <= self.hours <= 72
            and self.interval in (1, 3, 6)
            and self.hours % self.interval == 0
            and self.output_minutes in (15, 30, 60, 180)
            and self.hours * 60 % self.output_minutes == 0
        ):
            raise ValueError(
                "Check grid dimensions, vertical levels, duration and forcing/output intervals"
            )
        if (
            self.cu not in (1, 3)
            or self.microphysics not in (6, 8)
            or self.feedback not in (0, 1)
        ):
            raise ValueError("Unsupported physics or feedback")
        if (
            self.ranks not in (1, 2, 4, 8, 16)
            or min(self.nx, self.ny) // math.ceil(math.sqrt(self.ranks)) < 12
        ):
            raise ValueError("Unsupported MPI decomposition")
        # Divide the output interval exactly, including all nest subcycles.
        proj = self.map_projection()
        if (
            proj not in ("lambert", "mercator", "polar")
            or (proj == "lambert" and not 10 <= abs(self.lat) <= 70)
            or (proj == "polar" and abs(self.lat) < 40)
            or (proj == "mercator" and abs(self.lat) > 45)
        ):
            raise ValueError("Projection unsuitable at this latitude. Try auto.")
        if any(a != 3 * b for a, b in zip(self.spacing, self.spacing[1:])):
            raise ValueError("Only 3:1 adjacent nests supported")
        factor = 3 ** (len(self.spacing) - 1)
        dt = max(
            v
            for v in range(factor, 4 * self.spacing[0] // 1000 + 1, factor)
            if 900 % v == 0
        )
        grids = []
        for i, dx in enumerate(self.spacing):
            if i and self.spacing[i - 1] != 3 * dx:
                raise ValueError("Only 3:1 adjacent nests supported")
            offsets = []
            for n in (self.nx, self.ny):
                if i and ((n - 1) % 3 or (n - 1) // 3 < 10):
                    raise ValueError(
                        "Use 3k+1 child dimensions and at least ten parent points of margin"
                    )
                offsets.append(1 + (n - 1) // 3 if i else 1)
            grids.append(
                dict(
                    id=i + 1,
                    dx=dx,
                    parent=max(1, i),
                    ratio=3 if i else 1,
                    i=offsets[0],
                    j=offsets[1],
                    dt=dt // (3**i),
                    cu=self.cu if dx > 4000 else 0,
                )
            )
        if (
            proj != "polar" and abs(self.lat) + self.ny * self.spacing[0] / 200000 > 80
        ) or max(self.nx, self.ny) * self.spacing[0] > 8000000:
            raise ValueError("Extent exceeds pilot projection envelope")
        cells = self.nx * self.ny * len(grids)
        frames = self.hours * 60 // self.output_minutes + 1
        count = self.hours // self.interval + 1
        return dict(
            projection=proj,
            recipe=asdict(self),
            grids=grids,
            finish=(start + timedelta(hours=self.hours)).strftime("%Y-%m-%d_%H:00:00"),
            files=[
                f"gfs.t{start.hour:02}z.pgrb2.0p25.f{lead:03}"
                for lead in range(0, self.hours + 1, self.interval)
            ],
            estimates=dict(
                horizontal_cells=cells,
                frames_per_domain=frames,
                ram_mib=math.ceil(
                    1024 * self.ranks + cells * self.levels * 1500 / 2**20
                ),
                input_mib=count * 550,
                history_mib=math.ceil(
                    cells * frames * (self.levels * 25 + 150) * 4 / 2**20
                ),
                scratch_mib=4096 + count * 2200,
                runtime_seconds=None,
            ),
            limitations=[
                "Approximate budgets only. Check actual terrain, GFS valid times and CFL.",
                "Identical dimensions on each nest. No qualification of direct fine-grid forcing.",
            ],
        )


def load_installations():
    directory = Path.home() / ".config/nwp-workstation"
    for config in (directory / "installations.json", directory / "forecast.json"):
        if not config.is_file():
            continue
        data = json.loads(config.read_text())
        for key in ("WRF_ROOT", "WPS_ROOT", "WPS_GEOG"):
            if (
                key in data
                and isinstance(data[key], str)
                and Path(data[key]).is_absolute()
            ):
                os.environ.setdefault(key, data[key])


def doctor():
    load_installations()
    paths = {
        "WRF_ROOT": "main/wrf.exe",
        "WPS_ROOT": "geogrid.exe",
        "WPS_GEOG": "topo_gmted2010_30s/index",
    }
    ram = None
    if Path("/proc/meminfo").is_file():
        ram = int(Path("/proc/meminfo").read_text().splitlines()[0].split()[1]) // 1024
    elif platform.system() == "Windows":
        import ctypes

        data = (ctypes.c_ulonglong * 8)()
        data[0] = 64
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(data)):
            ram = data[1] // 2**20

    def located(key, probe):
        return bool(os.getenv(key) and (Path(os.environ[key]) / probe).is_file())

    return dict(
        distribution=platform.freedesktop_os_release().get("PRETTY_NAME")
        if platform.system() == "Linux" and Path("/etc/os-release").is_file()
        else platform.platform(),
        other_checks={
            name: located(key, name)
            for key, name in [
                ("WRF_ROOT", "main/real.exe"),
                ("WPS_ROOT", "ungrib.exe"),
                ("WPS_ROOT", "metgrid.exe"),
                ("WPS_ROOT", "ungrib/Variable_Tables/Vtable.GFS"),
            ]
        },
        gpu_utility=bool(shutil.which("nvidia-smi")),
        wsl_command=bool(shutil.which("wsl.exe")),
        ram_mib=ram,
        os=platform.system(),
        wsl="microsoft" in platform.release().lower(),
        python=platform.python_version(),
        cpu=platform.processor(),
        cores=os.cpu_count(),
        free_gib=shutil.disk_usage(".").free // 2**30,
        commands={
            x: bool(shutil.which(x))
            for x in "mpirun gfortran gcc nc-config nf-config ncdump h5cc grib_ls".split()
        },
        installations={
            k: bool(os.getenv(k) and (Path(os.environ[k]) / v).is_file())
            for k, v in paths.items()
        },
        repair="Set WRF_ROOT, WPS_ROOT and WPS_GEOG on Linux for simulation. See docs/wrf.md.",
    )


def scores(forecast, observed, threshold=1.0):
    """Matched nonnegative interval precipitation in mm."""
    if not forecast or len(forecast) != len(observed) or len(forecast) > 100000:
        raise ValueError("Need 1–100000 matched samples")
    if (
        any(
            type(x) not in (float, int) or not math.isfinite(x) or not 0 <= x <= 1e6
            for seq in (forecast, observed, [threshold])
            for x in seq
        )
        or threshold == 0
    ):
        raise ValueError("Use finite nonnegative mm and positive threshold")
    errors = [f - o for f, o in zip(forecast, observed)]
    h, m, a = [
        sum(
            (f >= threshold, o >= threshold) == pair for f, o in zip(forecast, observed)
        )
        for pair in [(1, 1), (0, 1), (1, 0)]
    ]
    n = len(errors)
    return dict(
        n=n,
        bias_mm=sum(errors) / n,
        mae_mm=sum(map(abs, errors)) / n,
        rmse_mm=math.sqrt(sum(x * x for x in errors) / n),
        hits=h,
        misses=m,
        false_alarms=a,
        pod=h / (h + m) if h + m else None,
        far=a / (h + a) if h + a else None,
        csi=h / (h + m + a) if h + m + a else None,
    )
