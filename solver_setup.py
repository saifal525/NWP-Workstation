"""Ubuntu 24.04 amd64. Only the fixed distribution package steps use privilege."""

import hashlib, os, platform, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path

BASE = Path.home() / ".local/share/nwp-workstation/solver"
PACKAGES = "build-essential gfortran m4 csh perl libnetcdf-dev libnetcdff-dev netcdf-bin libhdf5-dev libopenmpi-dev openmpi-bin zlib1g-dev libpng-dev time python3-venv file tar gzip ca-certificates".split()
SOURCES = {
    "WRF": (
        "https://github.com/wrf-model/WRF/releases/download/v4.7.1/v4.7.1.tar.gz",
        104140946,
        "11186188b033d26332e31769c1f7aff9349406920a7f72eeb256d5881f7223f4",
    ),
    "WPS": (
        "https://codeload.github.com/wrf-model/WPS/tar.gz/refs/tags/v4.7.0",
        4544769,
        "5232d20d7556338391b66aba45824d4fcd6c42712ebe9325f359f3c6cf043808",
    ),
    "WPS_GEOG": (
        "https://www2.mmm.ucar.edu/wrf/src/wps_files/geog_high_res_mandatory.tar.gz",
        2772782816,
        "89b026b9db0a03c0c995e53b4a1d99663af1f6bda21b3b34c3c2c07386da5493",
    ),
}
BUILD = BASE / "4.7.1-4.7.0"
PROBES = {
    "WRF_ROOT": ["main/real.exe", "main/wrf.exe", "run/LANDUSE.TBL"],
    "WPS_ROOT": [
        "geogrid.exe",
        "metgrid.exe",
        "ungrib.exe",
        "ungrib/Variable_Tables/Vtable.GFS",
        "geogrid/GEOGRID.TBL.ARW",
        "metgrid/METGRID.TBL.ARW",
    ],
    "WPS_GEOG": [
        "topo_gmted2010_30s/index",
        "soiltype_top_30s/index",
        "modis_landuse_20class_30s_with_lakes/index",
    ],
}


def supported():
    if sys.platform != "linux" or platform.machine() != "x86_64":
        return False
    info = platform.freedesktop_os_release()
    return info.get("ID") == "ubuntu" and info.get("VERSION_ID") == "24.04"


def missing(packages):
    return [
        p
        for p in packages
        if subprocess.run(
            ["/usr/bin/dpkg-query", "-W", "-f=${db:Status-Status}", p],
            capture_output=True,
            text=True,
        ).stdout
        != "installed"
    ]


def dependencies(packages, notify):
    needed = missing(packages)
    if not needed:
        return
    notify("Installing Ubuntu packages · " + ", ".join(needed))
    if os.environ.get("WSL_DISTRO_NAME") and shutil.which("wsl.exe"):
        cmd = [
            "wsl.exe",
            "--distribution",
            os.environ["WSL_DISTRO_NAME"],
            "--user",
            "root",
            "--cd",
            "/",
            "--exec",
        ]
    elif shutil.which("pkexec"):
        cmd = ["/usr/bin/pkexec"]
    else:
        raise ValueError(
            "Ubuntu package installation needs a graphical PolicyKit session or WSL interoperability."
        )
    for args in (
        ["update"],
        ["install", "--no-remove", "--no-install-recommends", "-y", *needed],
    ):
        subprocess.run(
            [
                *cmd,
                "/usr/bin/env",
                "DEBIAN_FRONTEND=noninteractive",
                "/usr/bin/apt-get",
                *args,
            ],
            cwd="/",
            check=True,
            timeout=1800,
        )
    if missing(packages):
        raise ValueError("Ubuntu packages are still missing")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def download(label, notify):
    url, size, expected = SOURCES[label]
    target = BASE / (expected + ".tar.gz")
    if target.is_file():
        notify("Checking saved " + label)
        if target.stat().st_size == size and digest(target) == expected:
            return target
        raise ValueError("Saved file failed verification. Inspect " + str(target))
    with tempfile.TemporaryDirectory(dir=BASE) as folder:
        temp = Path(folder) / "download"
        with urllib.request.urlopen(url, timeout=90) as resp, temp.open("xb") as f:
            if not resp.geturl().startswith("https://"):
                raise ValueError("Insecure download refused")
            while block := resp.read(2**20):
                if f.tell() + len(block) > size:
                    raise ValueError("Unexpected archive size")
                f.write(block)
                notify(f"Downloading {label} · {f.tell() * 100 // size}%")
        if temp.stat().st_size != size or digest(temp) != expected:
            raise ValueError("Incomplete or changed archive for " + label)
        temp.replace(target)
    return target


def validate(key, path):
    for name in PROBES[key]:
        p = path / name
        if not p.is_file():
            raise ValueError("Missing " + str(p))
        if name.endswith(".exe") and not os.access(p, os.X_OK):
            raise ValueError("Cannot execute " + str(p))


def paths():
    return {
        "WRF_ROOT": BUILD / "WRF",
        "WPS_ROOT": BUILD / "WPS",
        "WPS_GEOG": BASE / "WPS_GEOG",
    }


def install(notify):
    if not supported() or os.geteuid() == 0:
        raise ValueError("Use Ubuntu 24.04 x86-64 with a regular user.")
    if any(
        c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./-"
        for c in str(BASE)
    ):
        raise ValueError(
            "Use a simple Linux home path without spaces for the Fortran build."
        )
    import fcntl

    BASE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (BASE / "install.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Installation already running")
        if (
            shutil.disk_usage(BASE).free
            < (18 if paths()["WPS_GEOG"].exists() else 52) * 2**30
        ):
            raise ValueError("Free at least 52 GiB before a fresh installation.")
        dependencies(PACKAGES, notify)
        with (BASE / "build.log").open("a") as log:
            build(log, notify)
        return {k: str(v) for k, v in paths().items()}


def enable_archiver(folder):
    # WRF can recompile io_int.o during the diffwrf target. Permit GNU ar to
    # rebuild that library even on filesystems with subsecond timestamps.
    file = folder / "Makefile"
    text = file.read_text()
    old = 'AR="INTERNAL_BUILD_ERROR_SHOULD_NOT_NEED_AR" diffwrf ;'
    if text.count(old) != 2:
        raise ValueError("Unexpected WRF build rules")
    file.write_text(text.replace(old, 'AR="ar" diffwrf ;'))


def build(log, notify):
    BUILD.mkdir(exist_ok=True)
    prefix = BUILD / "netcdf"
    prefix.mkdir(exist_ok=True)
    for name, dest in {
        "lib": "/usr/lib/x86_64-linux-gnu",
        "include": "/usr/include",
        "bin": "/usr/bin",
    }.items():
        if not (prefix / name).exists():
            (prefix / name).symlink_to(dest)
    env = dict(
        HOME=str(Path.home()),
        PATH="/usr/bin:/bin",
        LANG="C",
        NETCDF=str(prefix),
        WRF_DIR=str(BUILD / "WRF"),
        WRFIO_NCD_LARGE_FILE_SUPPORT="1",
        J="-j 4",
    )

    def run(folder, args, answers=None):
        subprocess.run(
            args,
            cwd=folder,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            input=answers,
            text=True,
            timeout=7200,
            check=True,
        )

    for key, folder in paths().items():
        label = folder.name
        if folder.is_symlink():
            raise ValueError("Unexpected link in managed installation")
        if folder.exists():
            try:
                validate(key, folder)
                notify("Reusing " + label)
                continue
            except ValueError:
                # Keep incomplete builds for diagnosis and allow a fresh attempt.
                if folder.is_symlink() or not folder.is_dir():
                    raise
                saved = Path(tempfile.mkdtemp(prefix="incomplete-", dir=BASE))
                folder.rename(saved / label)
        archive = download(label, notify)
        if label == "WPS_GEOG" and shutil.disk_usage(BASE).free < 42 * 2**30:
            raise ValueError("Free at least 42 GiB for geography and a first forecast.")
        notify("Extracting " + label)
        with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
            run(
                tmp,
                [
                    "tar",
                    "--no-same-owner",
                    "--no-same-permissions",
                    "-xzf",
                    str(archive),
                ],
            )
            original = (
                Path(tmp)
                / {"WRF": "WRFV4.7.1", "WPS": "WPS-4.7.0", "WPS_GEOG": "WPS_GEOG"}[
                    label
                ]
            )
            original.rename(folder)
        try:
            if label == "WRF":
                ram_kib = next(
                    int(line.split()[1])
                    for line in Path("/proc/meminfo").read_text().splitlines()
                    if line.startswith("MemAvailable:")
                )
                count = max(
                    1,
                    min(8, len(os.sched_getaffinity(0)) // 2, ram_kib // (2 * 1024**2)),
                )
                notify(f"Compiling WRF 4.7.1 · {count} build workers")
                enable_archiver(folder)
                run(folder, ["./configure"], "34\n1\n")
                run(folder, ["./compile", "-j", str(count), "em_real"])
            if label == "WPS":
                notify("Compiling WPS 4.7.0 with GRIB2 support")
                run(folder, ["./configure", "--build-grib2-libs"], "1\n")
                run(folder, ["./compile"])
            validate(key, folder)
        except Exception:
            failed = Path(tempfile.mkdtemp(prefix="failed-", dir=BASE))
            folder.rename(failed / label)
            raise
