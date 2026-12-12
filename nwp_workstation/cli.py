"""Shared command entry point."""

import json, argparse, os
from pathlib import Path
from .core import Recipe, scores, doctor
from . import jobs


def main():
    from .core import load_installations

    load_installations()
    parser = argparse.ArgumentParser(prog="nwp")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("capabilities")
    p = sub.add_parser("compare-rain")
    p.add_argument("left")
    p.add_argument("right")
    p.add_argument("valid")
    p.add_argument("--hours", type=int, default=3)
    p.add_argument("--domain", type=int, default=1)
    p = sub.add_parser("bounds")
    p.add_argument("file", type=Path)
    p.add_argument(
        "box", type=float, nargs=4, metavar="DEGREES", help="west south east north"
    )
    p = sub.add_parser("availability")
    p.add_argument("file", type=Path)
    p.add_argument("--latest", action="store_true")
    p = sub.add_parser("guide")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--recipe", type=Path)
    group.add_argument("--ask")
    p.add_argument("--inputs", type=Path)
    p = sub.add_parser("local")
    p.add_argument("question")
    p = sub.add_parser("suggest")
    p.add_argument("question")
    p.add_argument("--allow-remote", action="store_true")
    p = sub.add_parser("fetch")
    p.add_argument("file", type=Path)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--budget-mib", type=int, required=True)
    for name in ("doctor", "mcp", "list"):
        sub.add_parser(name)
    for name in ("status", "cancel", "diagnose", "report"):
        sub.add_parser(name).add_argument("id")
    for name in ("domain", "plan", "prepare", "run", "verify", "sounding", "compare"):
        p = sub.add_parser(name)
        p.add_argument("file", type=Path)
        if name == "run":
            p.add_argument("--inputs", type=Path, required=True)
        if name in ("prepare", "sounding", "compare"):
            p.add_argument("target", type=Path)
    for name in ("demo", "plot", "animate", "point", "start"):
        p = sub.add_parser(name)
        if name == "start":
            p.add_argument("data", type=Path, nargs="?")
            p.add_argument("--open", action="store_true")
        else:
            p.add_argument("data", type=Path)
        if name in ("plot", "animate"):
            p.add_argument("target", type=Path)
        if name == "plot":
            p.add_argument("--index", type=int, default=0)
        if name == "point":
            p.add_argument("lat", type=float)
            p.add_argument("lon", type=float)
        if name == "start":
            p.add_argument("--port", type=int, default=8931)
        if name != "demo":
            p.add_argument("--domain", type=int, choices=[1, 2, 3], default=1)
        p.add_argument(
            "--product",
            choices=[
                "rain",
                "temperature",
                "humidity",
                "pressure",
                "wind",
                "dewpoint",
                "pbl",
            ],
            default="temperature",
        )
    a = parser.parse_args()
    try:
        result = dispatch(a)
        if result is not None:
            print(json.dumps(result, indent=2, allow_nan=False))
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        IndexError,
        ImportError,
        RuntimeError,
    ) as e:
        parser.error(str(e))


def dispatch(a):
    c = a.command
    if c == "capabilities":
        from .workflows import capabilities

        return capabilities()
    if c == "compare-rain":
        from .comparison import rain_pair

        return rain_pair(a.left, a.right, a.valid, a.hours, a.domain)
    if c == "guide":
        from .operate import guided

        return guided(a.recipe, a.ask, a.inputs)
    if c in ("bounds", "availability"):
        from .planning import availability, from_bounds

        r = Recipe(**json.loads(a.file.read_text()))
        return (
            availability(r, a.latest) if c == "availability" else from_bounds(r, *a.box)
        )
    if c == "local":
        import asyncio
        from .local import route

        try:
            return asyncio.run(route(a.question))
        except Exception as exc:
            raise ValueError(
                "Local tool request failed. Check model support, endpoint and required fields."
            ) from exc
    if c == "suggest":
        from .assistant import suggest

        return suggest(a.question, a.allow_remote)
    if c == "fetch":
        from .gfs import fetch

        return fetch(Recipe(**json.loads(a.file.read_text())), a.cache, a.budget_mib)
    if c == "doctor":
        return doctor()
    if c == "mcp":
        from .agent import server

        return server.run(transport="stdio")
    if c == "list":
        return jobs.listing()
    if c in ("diagnose", "report"):
        from . import workflows

        return getattr(workflows, c)(a.id)
    if c == "status":
        return jobs.status(a.id)
    if c == "cancel":
        return jobs.cancel(a.id)
    if hasattr(a, "file"):
        obj = json.loads(a.file.read_text())
        if c == "verify":
            return scores(**obj)
        if c == "sounding":
            from .view import sounding

            return sounding(obj, a.target)
        r = Recipe(**obj)
        if c == "domain":
            from .domain import preview

            return preview(r)
        if c == "plan":
            return r.plan()
        if c == "compare":
            x, y = (
                r.plan()["recipe"],
                Recipe(**json.loads(a.target.read_text())).plan()["recipe"],
            )
            return {k: [x[k], y[k]] for k in x if x[k] != y[k]}
        if c == "prepare":
            from .wrf import namelists

            data = namelists(r, os.environ["WPS_GEOG"])
            a.target.mkdir()
            for name, s in data.items():
                (a.target / name).write_text(s)
            return r.plan()
        if c == "run":
            return jobs.submit(r, a.inputs)
    from . import view

    if c == "demo":
        return view.demo(a.data)
    if c == "start":
        import uvicorn
        from .api import create

        if not a.data:
            a.data = Path.home() / ".local/share/nwp-workstation/demo-v1.nc"
            a.data.parent.mkdir(parents=True, exist_ok=True)
            if not a.data.exists():
                view.demo(a.data)
        url = f"http://127.0.0.1:{a.port}/"
        print("Viewer", url, flush=True)
        if a.open:
            import threading, webbrowser

            threading.Timer(1.5, webbrowser.open, args=[url]).start()
        return uvicorn.run(create(a.data, a.domain), host="127.0.0.1", port=a.port)
    frames = view.timeline(a.data, a.domain)
    if c == "point":
        return view.point(frames, a.lat, a.lon, a.product)
    if c == "animate":
        return view.animate(frames, a.product, a.target)
    if c == "plot":
        data = view.render(frames[a.index], a.product)
        with a.target.open("xb") as f:
            f.write(data)


if __name__ == "__main__":
    main()
