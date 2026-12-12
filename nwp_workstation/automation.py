"""Local operator preauthorizes one exact recipe and forcing directory."""

import os, hashlib, json
from pathlib import Path
from dataclasses import asdict
from . import jobs
from .core import Recipe


def enabled():
    return bool(os.getenv("NWP_APPROVED_RECIPE") and os.getenv("NWP_INPUTS"))


def identity(r):
    r.plan()
    return hashlib.sha256(
        json.dumps(asdict(r), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def approved():
    if not enabled():
        raise ValueError("No operator approval configured")
    source = Path(os.environ["NWP_APPROVED_RECIPE"])
    if not source.is_absolute() or not Path(os.environ["NWP_INPUTS"]).is_absolute():
        raise ValueError("Operator paths must be absolute")
    r = Recipe(**json.loads(source.read_text()))
    return r, identity(r)


def authorize(config):
    r, signature = approved()
    if identity(config) != signature:
        raise ValueError("Recipe differs from the approved experiment")
    return r, signature


def launch(config):
    r, key = authorize(config)
    jobs.root().mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with (jobs.root() / (".used-" + key)).open("x") as marker:
            result = jobs.submit(r, Path(os.environ["NWP_INPUTS"]))
            marker.write(result["id"])
    except FileExistsError as exc:
        raise ValueError("Approval already spent in this experiment root") from exc
    return result


def stop(job_id):
    _, key = approved()
    record = jobs.root() / (".used-" + key)
    if not record.is_file() or record.read_text() != job_id:
        raise ValueError("Unapproved job")
    return jobs.cancel(job_id)
