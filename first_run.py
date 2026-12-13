"""Cross-platform installer. No shell evaluation, global pip or user profile edits."""

import argparse, subprocess, sys, os, json, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WINDOWS = os.name == "nt"
ENV = ROOT / (".nwp-win" if WINDOWS else ".nwp-linux")


def desktop_environment():
    # Keep large dependency trees on the Linux filesystem under WSL.
    if not WINDOWS and ROOT.parts[1:2] == ("mnt",):
        import hashlib

        edition = hashlib.sha256(
            str(ROOT).encode() + (ROOT / "pyproject.toml").read_bytes()
        ).hexdigest()[:16]
        return Path.home() / ".local/share/nwp-workstation/desktop" / edition
    return ENV


if not WINDOWS and "--desktop" in sys.argv:
    ENV = desktop_environment()
BIN = ENV / ("Scripts" if WINDOWS else "bin")
PY = BIN / ("python.exe" if WINDOWS else "python")
CLI = BIN / ("nwp.exe" if WINDOWS else "nwp")
PROFILES = {
    "viewer": "viewer",
    "science": "viewer,science",
    "wrf": "viewer,science",
    "agent": "viewer,science,agent",
    "full": "viewer,science,agent,test",
}


def call(*cmd):
    subprocess.run([str(x) for x in cmd], check=True, cwd=ROOT)


def choice_requested(args):
    return args.profile in ("wrf", "full")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("profile", choices=PROFILES, nargs="?")
    p.add_argument(
        "--desktop",
        action="store_true",
        help="Keep Windows-mounted forecast dependencies in Linux home",
    )
    p.add_argument("--check", action="store_true")
    p.add_argument(
        "--yes",
        action="store_true",
        help="Install selected Python packages and skip demo launch",
    )
    args = p.parse_args()
    from nwp_workstation.core import doctor

    print("NWP Workstation  |  First start")
    system = doctor()
    print(json.dumps(system, indent=2))
    if WINDOWS and shutil.which("wsl.exe"):
        subprocess.run(["wsl.exe", "--list", "--verbose"])
    if not args.profile and not args.check:
        args.profile = (
            input("Profile [science], viewer, wrf, agent or full? ").strip().lower()
            or "science"
        )
    if (
        sys.platform == "linux"
        and choice_requested(args)
        and not args.yes
        and not args.check
        and shutil.which("apt-get")
    ):
        missing = [k for k, v in system["commands"].items() if not v]
        if missing:
            print("Missing optional Linux utilities:", ", ".join(missing))
            packages = "build-essential gfortran m4 csh perl libnetcdf-dev libnetcdff-dev netcdf-bin libhdf5-dev hdf5-tools libopenmpi-dev openmpi-bin libeccodes-tools zlib1g-dev libpng-dev".split()
            print("Suggested Ubuntu packages:", " ".join(packages))
            if (
                input(
                    "Install compiler, MPI and scientific libraries with sudo apt-get? Review apt changes before accepting [y/N] "
                ).lower()
                == "y"
            ):
                call("sudo", "apt-get", "update")
                call("sudo", "apt-get", "install", *packages)
    if PY.exists():
        if not (ENV / "pyvenv.cfg").is_file():
            sys.exit("Unexpected environment. Check the installation directory.")
        print("Existing environment", ENV)
        call(PY, "-m", "pip", "check")
    if args.check:
        return
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11 or newer is required.")
    choice = args.profile
    if choice not in PROFILES:
        sys.exit("Unknown profile")
    if WINDOWS and choice == "wrf":
        sys.exit("Use the WSL option in setup.cmd for simulations.")
    if choice in ("wrf", "full"):
        print(
            "WRF requires a Linux MPI build, WPS and static geography. See docs/wrf.md."
        )
    print("Install or update NWP and missing Python dependencies in", ENV)
    if (
        not args.yes
        and input("Continue with " + choice + " from PyPI? [y/N] ").lower() != "y"
    ):
        return
    if not PY.exists():
        if ENV.exists():
            sys.exit("Incomplete environment. Inspect it manually.")
        import venv

        venv.create(ENV, with_pip=True)
    call(
        PY,
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--index-url",
        "https://pypi.org/simple",
        "." + "[" + PROFILES[choice] + "]",
    )
    call(PY, "-m", "pip", "check")
    call(CLI, "doctor")
    if choice in ("wrf", "full") and not WINDOWS and not args.yes:
        locations = {}
        for key, probe in [
            ("WRF_ROOT", "main/wrf.exe"),
            ("WPS_ROOT", "geogrid.exe"),
            ("WPS_GEOG", "topo_gmted2010_30s/index"),
        ]:
            if system["installations"][key]:
                continue
            value = input(key + " directory (Enter to skip): ").strip()
            if value:
                path = Path(value).expanduser().resolve()
                if not (path / probe).is_file():
                    sys.exit("Missing " + probe)
                locations[key] = str(path)
        if locations:
            config = Path.home() / ".config/nwp-workstation/installations.json"
            config.parent.mkdir(parents=True, exist_ok=True)
            if config.exists():
                print("Keeping existing configuration", config)
            else:
                with config.open("x") as f:
                    json.dump(locations, f, indent=2)
                print("Saved", config)
    print("Executable", CLI)
    if (
        not args.yes
        and choice in ("agent", "full")
        and input(
            "Enable a local Chat Completions server for this session? [y/N] "
        ).lower()
        == "y"
    ):
        base = (
            input("Local API URL [http://127.0.0.1:8000/v1] ").strip()
            or "http://127.0.0.1:8000/v1"
        )
        from urllib.parse import urlsplit

        parts = urlsplit(base)
        if (
            parts.hostname not in ("127.0.0.1", "::1")
            or parts.username
            or parts.password
            or parts.scheme not in ("http", "https")
        ):
            sys.exit("Use a loopback endpoint without credentials.")
        os.environ["NWP_AI_BASE"] = base
        os.environ["NWP_AI_MODEL"] = input("Exact model ID from your server: ").strip()
    if not args.yes and input("Open the offline viewer? [Y/n] ").lower() != "n":
        call(CLI, "start", "--open")


if __name__ == "__main__":
    main()
