"""Opt-in Linux test of operator-approved submission, duplicate prevention and cancellation."""

import os, time, sys, uuid
from pathlib import Path
from nwp_workstation import jobs, automation


def wait(key, states):
    for _ in range(1200):
        s = jobs.status(key)
        if s["status"] in states:
            return s
        if s["status"] == "failed":
            raise RuntimeError(s)
        time.sleep(1)
    raise TimeoutError("Worker still active. Inspect " + key)


if __name__ == "__main__":
    os.environ["NWP_APPROVED_RECIPE"] = str(Path(sys.argv[1]).resolve())
    os.environ["NWP_INPUTS"] = str(Path(sys.argv[2]).resolve())
    cfg, _ = automation.approved()
    base = jobs.root()
    for cancel in (True, False):
        os.environ["NWP_EXPERIMENTS"] = str(base / uuid.uuid4().hex)
        key = automation.launch(cfg)["id"]
        print(jobs.folder(key), flush=True)
        try:
            automation.launch(cfg)
        except ValueError as e:
            assert "spent" in str(e)
        else:
            raise AssertionError("Duplicate accepted")
        if cancel:
            wait(key, {"running"})
            automation.stop(key)
            print(wait(key, {"cancelled"})["status"], flush=True)
        else:
            print(wait(key, {"complete"})["completed"], flush=True)
