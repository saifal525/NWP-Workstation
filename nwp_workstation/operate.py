"""Interactive, inspectable workflow for both conventional and local-model users."""

import json, sys
from pathlib import Path
from .core import Recipe, doctor
from . import jobs, gfs
from .planning import availability


def guided(file, question, inputs):
    if question:
        from .assistant import suggest

        config = suggest(question)["recipe"]
    else:
        config = json.loads(file.read_text())
    r = Recipe(**config)
    print(json.dumps(r.plan(), indent=2))
    if sys.platform != "linux":
        return dict(
            status="planned", next="Use WSL2 or Linux to execute", recipe=config
        )
    info = doctor()
    if (
        not all(info["installations"].values())
        or not all(info["other_checks"].values())
        or not info["commands"]["mpirun"]
    ):
        raise ValueError(
            "Install or select external WRF/WPS and MPI before execution. Run nwp doctor."
        )
    if inputs is None:
        if input("Check the exact GFS cycle online? [y/N] ").lower() != "y":
            return dict(status="planned")
        inventory = availability(r)
        if inventory["state"] != "listed":
            return inventory
        size = (inventory["bytes"] + 2**20 - 1) // 2**20
        if (
            input(f"Download up to {size} MiB into the local GFS cache? [y/N] ").lower()
            != "y"
        ):
            return dict(status="planned")
        inputs = Path(
            gfs.fetch(r, Path.home() / ".cache/nwp-workstation/gfs", size)["inputs"]
        )
    for i, name in enumerate(r.plan()["files"]):
        gfs.check(inputs / name, r, i * r.interval)
    if input("Type RUN to start the exact reviewed simulation: ") != "RUN":
        return dict(status="prepared")
    return jobs.submit(r, inputs)
