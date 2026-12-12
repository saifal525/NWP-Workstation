"""Local job directory operations. Job identifiers are never paths."""

import json, os, sys, subprocess, re, uuid
from pathlib import Path
from .core import Recipe


def root():
    return Path(
        os.getenv("NWP_EXPERIMENTS", str(Path.home() / "nwp-experiments"))
    ).resolve()


def folder(key):
    if not re.fullmatch("[0-9a-f]{32}", key):
        raise ValueError("Expected experiment ID")
    d = root() / key
    if d.is_symlink() or not d.is_dir():
        raise ValueError("Unknown job")
    return d


def status(key):
    return json.loads((folder(key) / "status.json").read_text())


def listing():
    paths = sorted(
        root().glob("*/status.json"), key=lambda x: x.stat().st_mtime, reverse=True
    )
    return [
        status(p.parent.name)
        for p in paths[:100]
        if re.fullmatch("[0-9a-f]{32}", p.parent.name) and not p.parent.is_symlink()
    ]


def cancel(key):
    if status(key)["status"] not in ("queued", "running"):
        raise ValueError("Job is terminal")
    (folder(key) / "cancel").touch()
    return dict(id=key, cancellation_requested=True)


def submit(recipe, inputs):
    if sys.platform != "linux":
        raise ValueError("Use Linux for WRF")
    recipe.plan()
    key = uuid.uuid4().hex
    d = root() / key
    d.mkdir(mode=0o700, parents=True)
    (d / "recipe.json").write_text(json.dumps(recipe.plan()["recipe"]))
    (d / "status.json").write_text(json.dumps(dict(id=key, status="queued")))
    with (d / "worker.log").open("wb") as f:
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "nwp_workstation.jobs",
                key,
                str(Path(inputs).resolve()),
            ],
            stdout=f,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    return dict(id=key, status="queued")


if __name__ == "__main__":
    import fcntl
    from .wrf import run

    key = sys.argv[1]
    d = folder(key)
    try:
        with (root() / ".solver.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(
                Recipe(**json.loads((d / "recipe.json").read_text())),
                Path(sys.argv[2]),
                root(),
                key,
            )
    except Exception as exc:
        if status(key)["status"] == "queued":
            tmp = d / "failed.tmp"
            tmp.write_text(
                json.dumps(
                    dict(
                        id=key,
                        status="failed",
                        error="Solver busy"
                        if isinstance(exc, BlockingIOError)
                        else str(exc),
                    )
                )
            )
            tmp.replace(d / "status.json")
        raise
