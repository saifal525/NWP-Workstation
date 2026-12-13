"""Trusted local Linux operator only. External installations remain read-only."""

from pathlib import Path
from datetime import datetime, timedelta
import hashlib, os, json, shutil, subprocess, time, signal, uuid, platform, sys
from .core import doctor


def namelists(r, geo):
    p = r.plan()
    g = p["grids"]
    n = len(g)
    start = datetime.strptime(r.start, "%Y-%m-%dT%HZ")
    end = start + timedelta(hours=r.hours)

    def group(name, **fields):
        return (
            "&"
            + name
            + "\n"
            + "".join(
                " "
                + k
                + " = "
                + ", ".join(
                    (".true." if x else ".false.") if type(x) == bool else repr(x)
                    for x in (v if isinstance(v, list) else [v])
                )
                + ",\n"
                for k, v in fields.items()
            )
            + "/\n"
        )

    def col(k):
        return [d[k] for d in g]

    def rep(x):
        return [x] * n

    dates = {
        prefix + "_" + k: rep(getattr(t, k))
        for prefix, t in [("start", start), ("end", end)]
        for k in ["year", "month", "day", "hour", "minute", "second"]
    }
    dims = dict(
        e_we=rep(r.nx),
        e_sn=rep(r.ny),
        i_parent_start=col("i"),
        j_parent_start=col("j"),
        parent_grid_ratio=col("ratio"),
    )
    if any(x in str(geo) for x in ("'", '"', "\n", "\r")):
        raise ValueError("Unsupported geography path")
    wps = group(
        "share",
        wrf_core="ARW",
        max_dom=n,
        start_date=rep(str(start).replace(" ", "_")),
        end_date=rep(p["finish"]),
        interval_seconds=r.interval * 3600,
        io_form_geogrid=2,
    )
    wps += group(
        "geogrid",
        parent_id=col("parent"),
        **dims,
        geog_data_res=rep("default"),
        dx=g[0]["dx"],
        dy=g[0]["dx"],
        map_proj=r.map_projection(),
        ref_lat=r.lat,
        ref_lon=r.lon,
        truelat1=(60 if r.lat > 0 else -60) if r.map_projection() == "polar" else r.lat,
        truelat2=r.lat,
        stand_lon=r.lon,
        geog_data_path=str(geo),
    )
    wps += group("ungrib", out_format="WPS", prefix="FILE") + group(
        "metgrid", fg_name="FILE", io_form_metgrid=2
    )
    wrf = group(
        "time_control",
        run_days=0,
        run_hours=r.hours,
        **dates,
        interval_seconds=r.interval * 3600,
        input_from_file=rep(True),
        history_interval=rep(r.output_minutes),
        frames_per_outfile=rep(1),
        restart=False,
        restart_interval=10000,
        io_form_history=2,
        io_form_restart=2,
        io_form_input=2,
        io_form_boundary=2,
    )
    wrf += group(
        "domains",
        time_step=g[0]["dt"],
        max_dom=n,
        **dims,
        e_vert=rep(r.levels),
        p_top_requested=5000,
        num_metgrid_levels=34,
        num_metgrid_soil_levels=4,
        dx=col("dx"),
        dy=col("dx"),
        grid_id=col("id"),
        parent_id=[0] + col("parent")[1:],
        parent_time_step_ratio=col("ratio"),
        feedback=r.feedback,
        smooth_option=0,
    )
    wrf += group(
        "physics",
        mp_physics=rep(r.microphysics),
        ra_lw_physics=rep(4),
        ra_sw_physics=rep(4),
        radt=rep(10),
        sf_sfclay_physics=rep(1),
        sf_surface_physics=rep(2),
        bl_pbl_physics=rep(1),
        bldt=rep(0),
        cu_physics=col("cu"),
        cudt=rep(5),
        isfflx=1,
        ifsnow=1,
        icloud=1,
        num_soil_layers=4,
        num_land_cat=21,
        sf_urban_physics=rep(0),
    )
    wrf += group("fdda") + group(
        "dynamics",
        w_damping=1,
        diff_opt=rep(2),
        km_opt=rep(4),
        damp_opt=3,
        zdamp=rep(5000.0),
        dampcoef=rep(0.2),
        non_hydrostatic=rep(True),
        moist_adv_opt=rep(1),
        scalar_adv_opt=rep(1),
    )
    wrf += (
        group(
            "bdy_control",
            spec_bdy_width=5,
            specified=[True] + [False] * (n - 1),
            nested=[False] + [True] * (n - 1),
        )
        + group("grib2")
        + group("namelist_quilt", nio_tasks_per_group=0, nio_groups=1)
    )
    return {"namelist.wps": wps, "namelist.input": wrf}


def digest(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def preflight(r, base):
    from .core import load_installations

    load_installations()
    if sys.platform != "linux":
        raise ValueError("Use the Linux or Windows WSL forecast launcher.")
    if not shutil.which("mpirun"):
        raise ValueError("Install MPI with mpirun.")
    if any(not os.environ.get(k) for k in ("WRF_ROOT", "WPS_ROOT", "WPS_GEOG")):
        raise ValueError("Select WRF, WPS and geography in forecast setup.")
    wrf, wps, geo = [Path(os.environ[k]) for k in ("WRF_ROOT", "WPS_ROOT", "WPS_GEOG")]
    if not (wps / "ungrib/Variable_Tables/Vtable.GFS").is_file():
        raise ValueError("Missing WPS GFS variable table")
    plan = r.plan()
    limits = plan["estimates"]
    ram = (
        int(
            next(
                l.split()[1]
                for l in Path("/proc/meminfo").read_text().splitlines()
                if l.startswith("MemAvailable:")
            )
        )
        // 1024
    )
    if (
        r.ranks > min(len(os.sched_getaffinity(0)), int(os.getenv("NWP_RANKS", "4")))
        or r.hours > int(os.getenv("NWP_HOURS", "12"))
        or limits["ram_mib"] > min(ram * 0.7, int(os.getenv("NWP_RAM_MIB", "8192")))
        or limits["scratch_mib"] + limits["history_mib"]
        > int(os.getenv("NWP_DISK_MIB", "20000"))
    ):
        raise ValueError("Resource policy exceeded")
    if r.spacing[0] < 9000:
        raise ValueError("GFS execution requires outer spacing >=9 km")
    if not (geo / "topo_gmted2010_30s/index").is_file():
        raise ValueError("Missing geography")
    names = ["geogrid", "ungrib", "metgrid", "real", "wrf"]
    programs = {
        k: ((wps if k in names[:3] else wrf / "main") / (k + ".exe")).resolve(
            strict=True
        )
        for k in names
    }
    while not base.exists():
        base = base.parent
    if (
        shutil.disk_usage(base).free / 2**20
        < limits["scratch_mib"] + limits["history_mib"] + 2048
    ):
        raise ValueError("Insufficient disk")

    if not all(p.is_file() and os.access(p, os.X_OK) for p in programs.values()):
        raise ValueError("Check solver executable permissions")
    return programs


def run(r, inputs, base, key=None):
    from .core import load_installations

    load_installations()
    plan = r.plan()
    if sys.platform != "linux":
        raise ValueError("Run inside Linux or WSL2")
    roots = [
        Path(os.environ[k]).resolve(strict=True)
        for k in ["WRF_ROOT", "WPS_ROOT", "WPS_GEOG"]
    ]
    wrf, wps, geo = roots
    files = [(inputs / x).resolve(strict=True) for x in plan["files"]]
    from .gfs import check

    for i, f in enumerate(files):
        check(f, r, i * r.interval)
    programs = preflight(r, base)
    limits = plan["estimates"]
    names = list(programs)
    base.mkdir(parents=True, exist_ok=True)
    if key is not None and (
        len(key) != 32 or any(c not in "0123456789abcdef" for c in key)
    ):
        raise ValueError("Invalid experiment ID")
    job = base / (key or uuid.uuid4().hex)
    if job.is_symlink() or (key and (job / "experiment.json").exists()):
        raise ValueError("Existing experiment")
    if key is None:
        job.mkdir(mode=0o700)
    print(job, flush=True)

    def save(name, obj):
        tmp = job / (name + ".tmp")
        tmp.write_text(json.dumps(obj, indent=2))
        tmp.replace(job / (name + ".json"))

    started = time.time()
    deadline = time.monotonic() + int(os.getenv("NWP_SECONDS", "1800"))
    state = dict(
        id=job.name, started=started, status="running", stage="prepare", completed=[]
    )
    save("status", state)
    try:
        if (job / "cancel").exists():
            raise InterruptedError("Cancelled")
        save("experiment", plan)
        save(
            "software_versions",
            dict(
                host=doctor(),
                binaries={k: digest(v) for k, v in programs.items()},
                python=platform.python_version(),
            ),
        )
        save(
            "input_manifest",
            [
                dict(
                    file=f.name,
                    bytes=f.stat().st_size,
                    sha256=digest(f),
                    source="local GFS",
                )
                for f in files
            ],
        )
        for name, data in namelists(r, geo).items():
            (job / name).write_text(data)
        for folder, table in [("geogrid", "GEOGRID.TBL"), ("metgrid", "METGRID.TBL")]:
            (job / folder).mkdir()
            (job / folder / table).symlink_to(
                (wps / folder / (table + ".ARW")).resolve(strict=True)
            )
        (job / "Vtable").symlink_to(
            (wps / "ungrib/Variable_Tables/Vtable.GFS").resolve(strict=True)
        )
        for i, f in enumerate(files):
            (job / ("GRIBFILE.A" + chr(65 + i // 26) + chr(65 + i % 26))).symlink_to(f)
        for f in (wrf / "run").iterdir():
            if f.is_file() and (
                f.suffix == ".TBL"
                or f.name.startswith(
                    (
                        "RRTM",
                        "CAM",
                        "ozone",
                        "aerosol",
                        "ETAMP",
                        "tr49",
                        "tr67",
                        "tr85",
                        "CCN",
                        "freeze",
                        "qr_acr",
                        "coeff",
                        "p3_lookup",
                        "termvel",
                    )
                )
            ):
                shutil.copyfile(f, job / f.name)
        env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
        for index, k in enumerate(names):
            state.update(stage=k)
            save("status", state)
            cmd = (["mpirun", "-np", str(r.ranks)] if k == "wrf" else []) + [
                str(programs[k])
            ]
            if (job / "cancel").exists():
                raise InterruptedError("Cancelled")
            with (job / (k + ".stdout")).open("w") as log:
                proc = subprocess.Popen(
                    cmd,
                    cwd=job,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                try:
                    while proc.poll() is None:
                        if (job / "cancel").exists():
                            raise InterruptedError("Cancelled")
                        if (
                            time.monotonic() > deadline
                            or shutil.disk_usage(job).free < 2**31
                        ):
                            raise TimeoutError("Time or disk limit")
                        time.sleep(0.5)
                finally:
                    if proc.poll() is None:
                        os.killpg(proc.pid, signal.SIGTERM)
                        try:
                            proc.wait(10)
                        except subprocess.TimeoutExpired:
                            os.killpg(proc.pid, signal.SIGKILL)
                            proc.wait()
            if proc.returncode:
                raise RuntimeError(f"{k} exited {proc.returncode}")
            if index >= 3:
                text = (job / "rsl.out.0000").read_text(errors="replace")
                if "SUCCESS COMPLETE " + k.upper() not in text:
                    raise RuntimeError(k + " lacks success marker")
                if k == "real":
                    for log in job.glob("rsl.*"):
                        log.rename(job / ("real." + log.name))
            for d in range(1, len(r.spacing) + 1):
                pattern = [
                    f"geo_em.d{d:02}.nc",
                    "FILE:*",
                    f"met_em.d{d:02}.*.nc",
                    f"wrfinput_d{d:02}",
                    f"wrfout_d{d:02}_*",
                ][index]
                expected = [1, len(files), len(files), 1, limits["frames_per_domain"]][
                    index
                ]
                if len([f for f in job.glob(pattern) if f.stat().st_size]) < expected:
                    raise RuntimeError("Missing " + pattern)
            state["completed"].append(k)
        for d in range(1, len(r.spacing) + 1):
            start = datetime.strptime(r.start, "%Y-%m-%dT%HZ")
            for i in range(limits["frames_per_domain"]):
                when = start + timedelta(minutes=i * r.output_minutes)
                if not (job / f"wrfout_d{d:02}_{when:%Y-%m-%d_%H:%M:%S}").is_file():
                    raise RuntimeError("Unexpected output cadence")
        state.update(
            status="complete", outputs=sorted(f.name for f in job.glob("wrfout*"))
        )
    except BaseException as exc:
        state.update(
            status="cancelled" if isinstance(exc, InterruptedError) else "failed",
            error=str(exc),
        )
        raise
    finally:
        state.update(ended=time.time())
        save("status", state)
    return state
