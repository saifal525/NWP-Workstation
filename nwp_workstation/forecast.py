"""Shared review, acquisition and launch for the local console and approved agents."""

import math, os, shutil
from pathlib import Path
from . import jobs, gfs, wrf


def cache():
    return Path(os.getenv("NWP_GFS_CACHE", str(jobs.root() / "gfs"))).resolve()


def inventory(recipe):
    cycle = cache() / recipe.start.replace("-", "")
    missing = []
    for i, name in enumerate(recipe.plan()["files"]):
        path = cycle / name
        if path.is_file():
            gfs.check(path, recipe, i * recipe.interval)
        else:
            missing.append(name)
    return dict(
        cycle=recipe.start,
        missing=missing,
        download_cap_mib=int(os.getenv("NWP_DOWNLOAD_MIB", "2200")),
    )


def check_idle():
    lockfile = jobs.root() / ".solver.lock"
    if os.name == "posix" and lockfile.is_file():
        import fcntl

        with lockfile.open("rb") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError(
                    "A forecast is already running. Check Jobs and wait for completion."
                ) from exc


def review(recipe):
    check_idle()
    wrf.preflight(recipe, jobs.root())
    result = inventory(recipe)
    size = 0
    if result["missing"]:
        from .planning import availability

        check = availability(recipe)
        if check["state"] != "listed":
            raise ValueError("Cycle unavailable. Try Find latest GFS.")
        size = math.ceil(check["bytes"] / 2**20)
        if size > result["download_cap_mib"]:
            raise ValueError(
                f"Cycle needs up to {size} MiB. Reduce duration or check download policy."
            )
        dest = cache()
        while not dest.exists():
            dest = dest.parent
        estimates = recipe.plan()["estimates"]
        if (
            shutil.disk_usage(dest).free // 2**20
            < size + 2048 + estimates["scratch_mib"] + estimates["history_mib"]
        ):
            raise ValueError("Insufficient free disk for download and simulation")
    return dict(**result, budget_mib=size, recipe=recipe.plan()["recipe"])


def launch(recipe, budget):
    check_idle()
    wrf.preflight(recipe, jobs.root())
    if budget:
        return jobs.submit(recipe, cache(), budget)
    if inventory(recipe)["missing"]:
        raise ValueError("Inputs changed. Review again.")
    return jobs.submit(recipe, cache() / recipe.start.replace("-", ""))


def outputs(key):
    state = jobs.status(key)
    if state["status"] != "complete":
        raise ValueError("Wait for completion")
    return {
        "id": key,
        "domains": [
            {
                "domain": i,
                "viewer": f"/?run={key}&domain={i}",
                "files": [
                    f for f in state["outputs"] if f.startswith(f"wrfout_d{i:02}_")
                ],
            }
            for i in (1, 2, 3)
            if any(f.startswith(f"wrfout_d{i:02}_") for f in state["outputs"])
        ],
    }
