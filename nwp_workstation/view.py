"""Offline synthetic fixture and WRF history products. Trusted local files only."""

from pathlib import Path
from threading import RLock
import io
import numpy as np
import netCDF4 as nc
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from PIL import Image

lock = RLock()


def demo(path):
    path = Path(path)
    if path.exists():
        raise FileExistsError(path)
    y, x = np.mgrid[34:43:65j, -105:-92:81j]
    with nc.Dataset(path, "w", clobber=False) as ds:
        ds.title = "Synthetic teaching example"
        for name, n in [
            ("Time", 9),
            ("south_north", 65),
            ("west_east", 81),
            ("DateStrLen", 19),
        ]:
            ds.createDimension(name, n)
        times = ds.createVariable("Times", "S1", ("Time", "DateStrLen"))
        for name, units in [
            ("XLAT", "degrees_north"),
            ("XLONG", "degrees_east"),
            ("T2", "K"),
            ("RAINC", "mm"),
            ("RAINNC", "mm"),
        ]:
            v = ds.createVariable(name, "f4", ("Time", "south_north", "west_east"))
            v.units = units
            total = np.zeros_like(x)
            for i in range(9):
                times[i] = np.array(list(f"2025-05-01_{i:02}:00:00"), "S1")
                z = np.exp(-((x + 103 - i) ** 2 / 3 + (y - 38 - 0.2 * i) ** 2 / 2))
                if i:
                    total += 4 * z
                v[i] = {
                    "XLAT": y,
                    "XLONG": x,
                    "T2": 295 - (y - 38) + 0.5 * i - 7 * z,
                    "RAINC": 0,
                    "RAINNC": total,
                }[name]


LABELS = {
    "temperature": ("2 m temperature (°C)", -20, 40, "coolwarm"),
    "rain": ("RAINC + RAINNC (mm)", 0, 80, "YlGnBu"),
    "wind": ("10 m wind speed (m/s)", 0, 30, "viridis"),
    "humidity": ("2 m relative humidity over water (%)", 0, 100, "BrBG"),
    "pressure": ("Surface pressure (hPa)", 700, 1050, "cividis"),
    "dewpoint": ("2 m dew point (°C)", -30, 30, "BrBG"),
    "pbl": ("Boundary layer height (m)", 0, 3500, "magma"),
}
REQUIRED = {
    "temperature": ["T2"],
    "rain": ["RAINC", "RAINNC"],
    "wind": ["U10", "V10"],
    "humidity": ["Q2", "PSFC", "T2"],
    "pressure": ["PSFC"],
    "dewpoint": ["Q2", "PSFC"],
    "pbl": ["PBLH"],
}


def has_profile(frame):
    import importlib.util

    with lock, nc.Dataset(frame[0]) as ds:
        if not all(
            k in ds.variables for k in ("T", "P", "PB", "PH", "PHB", "W", "QVAPOR")
        ):
            return []
    return ["section", "time-height"] + (
        ["sounding"] if importlib.util.find_spec("metpy") else []
    )


def products(frame):
    with lock, nc.Dataset(frame[0]) as ds:
        return [
            k for k, v in REQUIRED.items() if all(name in ds.variables for name in v)
        ]


def moisture(q, p, t=None):
    e = p * q / (0.622 + q) / 100
    if t is not None:
        return 100 * e / (6.112 * np.exp(17.67 * t / (t + 243.5)))
    with np.errstate(divide="ignore", invalid="ignore"):
        log = np.log(e / 6.112)
        return 243.5 * log / (17.67 - log)


def timeline(path, domain=1):
    path = Path(path)
    files = sorted(path.glob(f"wrfout_d{domain:02}_*")) if path.is_dir() else [path]
    if not files or len(files) > 300:
        raise ValueError("Select 1–300 d01 files")
    frames = []
    with lock:
        for f in files:
            with nc.Dataset(f) as ds:
                if len(ds.dimensions["Time"]) > 300:
                    raise ValueError("Time dimension too long")
                for i, t in enumerate(ds["Times"][:]):
                    frames.append(
                        (
                            f,
                            i,
                            t.tobytes().decode("ascii"),
                            getattr(ds, "title", "") == "Synthetic teaching example",
                        )
                    )
    if not 1 <= len(frames) <= 300:
        raise ValueError("Select 1–300 frames")
    if any(a[2] >= b[2] for a, b in zip(frames, frames[1:])):
        raise ValueError("Ambiguous timeline")
    return frames


def field(frame, product):
    f, i, label, _ = frame

    def get(k, unit=None):
        v = ds[k]
        if v.ndim != 3 or np.prod(v.shape[1:]) > 2_000_000:
            raise ValueError("Requires compact 2D horizontal fields")
        if unit and getattr(v, "units", "").strip() != unit:
            raise ValueError("Unexpected units for " + k)
        return np.ma.filled(v[i].astype(float), np.nan)

    with lock, nc.Dataset(f) as ds:
        x, y = get("XLONG"), get("XLAT")
        if product == "temperature":
            a = get("T2", "K") - 273.15
        elif product == "pressure":
            a = get("PSFC", "Pa") / 100
        elif product == "pbl":
            a = get("PBLH", "m")
        elif product == "wind":
            a = np.hypot(get("U10", "m s-1"), get("V10", "m s-1"))
        elif product in ("humidity", "dewpoint"):
            a = moisture(
                get("Q2", "kg kg-1"),
                get("PSFC", "Pa"),
                get("T2", "K") - 273.15 if product == "humidity" else None,
            )
        elif product == "rain":
            if "I_RAINC" in ds.variables and np.any(get("I_RAINC") > 0):
                raise ValueError("Bucket counters unsupported")
            if "I_RAINNC" in ds.variables and np.any(get("I_RAINNC") > 0):
                raise ValueError("Bucket counters unsupported")
            a = get("RAINC", "mm") + get("RAINNC", "mm")
        else:
            raise ValueError("Unknown field")
        if np.ptp(x) > 180:
            x = np.degrees(np.unwrap(np.unwrap(np.radians(x), axis=1), axis=0))
        return x, y, a


def point(frames, lat, lon, product):
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid coordinates")
    rows = []
    for frame in frames:
        x, y, a = field(frame, product)
        d = (
            np.sin(np.radians(y - lat) / 2) ** 2
            + np.cos(np.radians(y))
            * np.cos(np.radians(lat))
            * np.sin(np.radians(x - lon) / 2) ** 2
        )
        j = np.unravel_index(np.nanargmin(d), x.shape)
        if not np.isfinite(a[j]):
            raise ValueError("Missing cell")
        rows.append(
            dict(
                utc=frame[2],
                lat=float(y[j]),
                lon=float((x[j] + 180) % 360 - 180),
                km=float(12742 * np.arcsin(np.sqrt(np.clip(d[j], 0, 1)))),
                value=float(a[j]),
            )
        )
    return rows


def render(frame, product):
    with lock:
        x, y, a = field(frame, product)
        fig, ax = plt.subplots(figsize=(8, 5), layout="constrained")
        try:
            temp = product != "rain"
            label, low, high, cmap = LABELS[product]
            norm = (
                matplotlib.colors.Normalize(low, high)
                if temp
                else matplotlib.colors.BoundaryNorm(
                    [0, 0.1, 0.25, 0.5, 1, 2, 4, 8, 12, 20, 30, 50, 80], 256
                )
            )
            mesh = ax.pcolormesh(x, y, a, cmap=cmap, shading="auto", norm=norm)
            fig.colorbar(mesh, label=label, extend="both" if temp else "max")
            ax.set(
                xlabel="Longitude (°E)",
                ylabel="Latitude (°N)",
                aspect=1 / np.cos(np.radians(np.mean(y))),
            )
            ax.set_title(
                ("SYNTHETIC" if frame[3] else "Local data")
                + "   /   "
                + frame[2].replace("_", " ")
                + " UTC",
                loc="left",
            )
            if np.ptp(x) < 180:
                import json
                from matplotlib.collections import LineCollection

                limits = ax.axis()
                origin = np.nanmean(x)
                for layer, lines in json.loads(
                    Path(__file__).with_name("outlines.json").read_bytes()
                ).items():
                    paths = []
                    for line in lines:
                        xy = np.array(line)
                        xy[:, 0] += 360 * np.round((origin - xy[:, 0]) / 360)
                        if np.max(np.abs(np.diff(xy[:, 0]))) < 180:
                            paths.append(xy)
                    ax.add_collection(
                        LineCollection(
                            paths,
                            colors="#233942",
                            linewidths=0.65 if layer == "coastline" else 0.42,
                            alpha=0.65,
                        )
                    )
                ax.axis(limits)
            ax.grid(alpha=0.18)
            b = io.BytesIO()
            fig.savefig(b, format="png", dpi=130)
            return b.getvalue()
        finally:
            plt.close(fig)


def animate(frames, product, target):
    if len(frames) > 48:
        raise ValueError("Limit animation to 48 frames")
    images = [Image.open(io.BytesIO(render(f, product))).convert("RGB") for f in frames]
    with Path(target).open("xb") as file:
        images[0].save(
            file,
            format="GIF",
            save_all=True,
            append_images=images[1:],
            duration=400,
            loop=0,
        )


def sounding(profile, target):
    from metpy.plots import SkewT
    from metpy.units import units

    p, t, td = np.asarray(profile, float).T
    if (
        len(p) < 3
        or not np.isfinite([p, t, td]).all()
        or np.any(np.diff(p) >= 0)
        or min(p) <= 0
        or np.any(td > t)
    ):
        raise ValueError("Check descending hPa and temperatures in Celsius")
    fig = plt.figure(figsize=(7, 7))
    try:
        sk = SkewT(fig)
        for v, c in [(t, "firebrick"), (td, "teal")]:
            sk.plot(p * units.hPa, v * units.degC, c)
        sk.plot_dry_adiabats()
        sk.plot_moist_adiabats()
        sk.ax.set_ylim(1050, 100)
        sk.ax.set_xlim(-45, 45)
        sk.ax.set_title("Temperature (red) and dew point (teal)")
        with Path(target).open("xb") as f:
            fig.savefig(f, format="png")
    finally:
        plt.close(fig)
