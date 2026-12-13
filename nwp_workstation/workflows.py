"""Operations shared by the shell, HTTP service and agent adapters."""

from pathlib import Path
import json, tempfile, sys
from . import jobs


def capabilities():
    return dict(
        solvers=["WRF-ARW via WPS"],
        inputs=["GFS 0.25 degree GRIB2"],
        analysis=["WRF NetCDF", "synthetic WRF-style NetCDF"],
        projections=["auto", "mercator", "lambert", "polar"],
        offline=True,
        managed_execution=sys.platform == "linux",
        products=[
            "temperature",
            "rain",
            "wind",
            "humidity",
            "pressure",
            "dewpoint",
            "pbl",
        ],
        units=dict(
            temperature="°C",
            rain="mm",
            wind="m/s",
            humidity="%",
            pressure="hPa",
            dewpoint="°C",
            pbl="m",
        ),
    )


def configure(r):
    from .wrf import namelists

    return namelists(r, "/replace/with/geography")


def diagnose(key):
    s = jobs.status(key)
    d = jobs.folder(key)
    notes = []
    for f in [d / "rsl.error.0000", d / "rsl.out.0000", d / "worker.log"] + [
        d / (name + ".stdout")
        for name in ["geogrid", "ungrib", "metgrid", "real", "wrf"]
    ]:
        if not f.is_file() or f.is_symlink():
            continue
        with f.open("rb") as stream:
            stream.seek(max(0, f.stat().st_size - 131072))
            text = stream.read().lower()
        for token, hint in [
            (b"cfl", "Inspect time step, terrain slopes and unstable columns."),
            (b"not enough slots", "Reduce ranks or check the scheduler allocation."),
            (b"no space left", "Check available space and quotas."),
            (b"mismatch", "Check vertical levels, dates and land categories."),
            (b"not found", "Check installation paths and every forcing time."),
            (b"missing values", "Check terrain and meteorological coverage."),
            (b"approval already spent", "Review the previous experiment."),
        ]:
            if token in text:
                notes.append(hint)
    return dict(
        id=key,
        status=s["status"],
        stage=s.get("stage"),
        possible_causes=sorted(set(notes)),
        caution="Heuristics only. Inspect local stage stdout and rsl files before retrying.",
    )


def output_frames(key, domain=1):
    from .view import timeline

    if domain not in (1, 2, 3):
        raise ValueError("Invalid domain")
    if jobs.status(key)["status"] != "complete":
        raise ValueError("Wait for completion")
    return timeline(jobs.folder(key), domain)


def save_map(key, domain, index, product):
    frames = output_frames(key, domain)
    if not 0 <= index < len(frames):
        raise ValueError("Invalid frame")
    from . import products

    png = products.render(frames, index, product)[0]
    folder = jobs.folder(key) / "plots"
    folder.mkdir(exist_ok=True)
    if folder.is_symlink():
        raise ValueError("Invalid plots directory")
    with tempfile.NamedTemporaryFile(
        prefix=f"{product}-d{domain:02}-", suffix=".png", dir=folder, delete=False
    ) as file:
        file.write(png)
    return dict(id=key, plot=Path(file.name).name, utc=frames[index][2], bytes=len(png))


def report(key):
    s = jobs.status(key)
    d = jobs.folder(key)
    if not (d / "experiment.json").is_file():
        raise ValueError("No experiment record yet")
    p = json.loads((d / "experiment.json").read_text())
    return dict(
        id=key,
        recipe=p["recipe"],
        grids=p["grids"],
        completed=s.get("completed", []),
        status=s["status"],
        elapsed_seconds=s["ended"] - s["started"] if "ended" in s else None,
        output_count=len(s.get("outputs", [])),
        limitations=p["limitations"] + ["Completion does not measure forecast skill."],
    )


def compare(a, b):
    x, y = report(a), report(b)
    return dict(
        left=a,
        right=b,
        changes={
            k: [x["recipe"].get(k), y["recipe"].get(k)]
            for k in x["recipe"].keys() | y["recipe"].keys()
            if x["recipe"].get(k) != y["recipe"].get(k)
        },
        elapsed_seconds=[x["elapsed_seconds"], y["elapsed_seconds"]],
        completed_files=[x["output_count"], y["output_count"]],
    )
