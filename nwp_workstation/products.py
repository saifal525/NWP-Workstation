"""Local diagnostics for compact, fixed-grid WRF history files."""

import io, json, math, warnings
from datetime import datetime, timedelta
from pathlib import Path
from importlib.util import find_spec
from functools import lru_cache
import numpy as np
from . import view
from .view import nc, plt, lock

KT = 3600 / 1852
LEVELS = (850, 700, 500, 250, 1000, 925, 600, 400, 300, 200)
THERMO = "P PB T QVAPOR"
HEIGHT = "PH PHB"
FLOW = "U V COSALPHA SINALPHA"
SURF = "U10 V10 COSALPHA SINALPHA"
RAIN = "RAINC RAINNC"
DBZ = THERMO + " QRAIN QSNOW QGRAUP"
# title, unit, palette, low, high, required inputs
SPECS = {
    "basic": ("Basic Plan · trailing 3 h", "mm", "YlGnBu", 0, 50, RAIN + " " + SURF),
    "fog": ("Fog Plan · 2 m RH", "%", "Greens", 70, 100, "Q2 T2 PSFC " + SURF),
    "trail": ("Rain & Thunder · last hour", "mm", "YlGnBu", 0, 50, RAIN),
    "pw": ("Precipitable water", "mm", "BrBG", 10, 60, "QVAPOR MU MUB DNW"),
    "gust": ("Maximum gust", "kt", "inferno", 0, 65, "WSGSMAX"),
    "maximum": ("Maximum saved 10 m wind to date", "kt", "turbo", 0, 50, "U10 V10"),
    "visibility": ("Model visibility", "m", "viridis", 0, 10000, "VIS"),
    "waves": ("Wind-sea height", "m", "ocean_r", 0, 8, "HTSGW_WIND"),
    "lightning": (
        "Total flash rate",
        "flashes/s",
        "plasma",
        0,
        1,
        "IC_FLASHRATE CG_FLASHRATE",
    ),
    "edr": ("Column peak EDR", "m^(2/3)/s", "inferno", 0, 0.8, "EDR"),
    "reflectivity": (
        "Simulated reflectivity · column max",
        "dBZ",
        "turbo",
        5,
        65,
        "REFL_10CM",
    ),
    "tracks": ("Storm tracks · ≥35 dBZ", "dBZ", "turbo", 5, 65, "REFL_10CM"),
    "cape": ("CAPE Index · surface", "J/kg", "YlOrRd", 0, 3000, THERMO + " PSFC T2 Q2"),
    "cin": ("Surface CIN", "J/kg", "Blues_r", -300, 0, THERMO + " PSFC T2 Q2"),
    "combined": (
        "CAPE + reflectivity contours",
        "J/kg",
        "YlOrRd",
        0,
        3000,
        THERMO + " PSFC T2 Q2",
    ),
    "freezing": (
        "Highest warm-layer top",
        "ft MSL",
        "coolwarm",
        0,
        21000,
        "T P PB " + HEIGHT,
    ),
    "lowest": (
        "Lowest 0 °C crossing",
        "m AGL",
        "coolwarm",
        0,
        6500,
        "T P PB HGT " + HEIGHT,
    ),
}
SHEAR = {"shear01": 1000, "shear015": 1500, "shear06": 6000}
for k, h in SHEAR.items():
    SPECS[k] = (
        f"0–{h / 1000:g} km shear · 10 m base",
        "kt",
        "turbo",
        0,
        60,
        f"{HEIGHT} HGT {FLOW} U10 V10",
    )
for k in ("low", "middle", "high"):
    SPECS[k] = (k.title() + " cloud cover", "%", "Blues", 0, 100, "CLDFRA P PB")
for h in LEVELS:
    SPECS[f"upper{h}"] = (
        f"{h} hPa · relative humidity",
        "%",
        "Greens",
        40,
        100,
        f"{THERMO} {FLOW} {HEIGHT}",
    )
for h in (850, 925):
    SPECS[f"front{h}"] = (
        f"{h} hPa · frontogenesis",
        "K / 100 km / 3 h",
        "RdBu_r",
        -8,
        8,
        f"{THERMO} {FLOW} {HEIGHT} MAPFAC_M",
    )
for k, title in zip(
    ("temperature", "rain", "wind", "humidity", "pressure", "dewpoint", "pbl"),
    (
        "2 m temperature",
        "Accumulated precipitation",
        "10 m wind speed",
        "2 m humidity",
        "Surface pressure",
        "2 m dew point",
        "Boundary-layer height",
    ),
):
    label, cmap_min, cmap_max, cmap = view.LABELS[k]
    SPECS[k] = (
        title,
        label.split("(")[-1].rstrip(")"),
        cmap,
        cmap_min,
        cmap_max,
        " ".join(view.REQUIRED[k]),
    )


def optional_sources(d):
    allowed = {
        "visibility": (["AFWA_VIS", "VIS"], ("m", "meters", "metres")),
        "gust": (["WSGSMAX"], ("m s-1", "m s^-1", "m/s", "ms-1", "m s**-1")),
        "waves": (["HTSGW_WIND"], ("m",)),
        "edr": (["EDR"], ("m2/3 s-1", "m^(2/3)/s")),
        "native": (["REFL_10CM"], ("dbz",)),
        "ic": (["IC_FLASHRATE"], ("flashes/s", "s-1", "1/s", "flashes s-1")),
        "cg": (["CG_FLASHRATE"], ("flashes/s", "s-1", "1/s", "flashes s-1")),
    }
    return {
        k: next(
            (
                v
                for v in names
                if v in d.variables
                and getattr(d[v], "units", "").lower().strip() in units
                and d[v].shape[-2:] == d["XLAT"].shape[-2:]
                and d[v].ndim
                in ((4,) if k == "edr" else (3, 4) if k == "native" else (3,))
            ),
            None,
        )
        for k, (names, units) in allowed.items()
    }


def catalog(frame):
    with lock, nc.Dataset(frame[0]) as d:
        available = set(d.variables)
        optional = optional_sources(d)
        if not optional["native"]:
            available.discard("REFL_10CM")
        result = {}
        for k, (title, unit, _, _, _, required) in SPECS.items():
            missing = set(required.split()) - available
            if k in ("visibility", "gust", "waves", "edr"):
                missing = (
                    set()
                    if optional[k]
                    else {required + " with compatible shape and units"}
                )
            if k == "lightning" and not (optional["ic"] and optional["cg"]):
                missing.add("flash rates in flashes/s")
            if (
                k == "pw"
                and getattr(d, "HYBRID_OPT", 0)
                and not {"C1H", "C2H"} <= available
            ):
                missing.add("hybrid coefficients")
            if k in ("reflectivity", "tracks", "combined"):
                if "REFL_10CM" in available:
                    missing.discard("REFL_10CM")
                elif set(DBZ.split()) <= available:
                    missing.discard("REFL_10CM")
                else:
                    missing.add("REFL_10CM or hydrometeors")
            if k.startswith("front") and not all(hasattr(d, a) for a in ("DX", "DY")):
                missing.add("grid spacing")
            if k in (
                "front850",
                "front925",
                "cape",
                "cin",
                "combined",
            ) and not find_spec("metpy"):
                missing.add("science profile")
            if k == "tracks" and not find_spec("scipy"):
                missing.add("science profile")
            result[k] = dict(title=title, unit=unit, missing=sorted(missing))
        return result


def chart_types(frame):
    with lock, nc.Dataset(frame[0]) as d:
        required = set(
            (
                THERMO
                + " "
                + HEIGHT
                + " "
                + FLOW
                + " "
                + SURF
                + " "
                + RAIN
                + " PSFC T2 Q2 HGT"
            ).split()
        )
        if not required.issubset(d.variables):
            return []
        return ["meteogram", "time-section"] + (
            ["tephigram"] if find_spec("metpy") else []
        )


def interpolate(z, a, target):
    """Interpolate between adjacent levels only, never through terrain or gaps."""
    hit = (z[:-1] <= target) & (target <= z[1:]) & (z[1:] > z[:-1])
    i = hit.argmax(axis=0)[None]

    def ends(x):
        return [np.take_along_axis(x, i + n, axis=0)[0] for n in (0, 1)]

    lo, hi = ends(z)
    x, y = ends(a)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(
            hit.any(axis=0), x + (y - x) * (target - lo) / (hi - lo), np.nan
        )


def freezing(t, z):
    """Highest warm-to-cold transition and lowest crossing in either direction."""
    high = np.full(t.shape[1:], np.nan)
    low = high.copy()
    prev = high.copy()
    alt = high.copy()
    zero = high.copy()
    for v, h in zip(t, z):
        good = np.isfinite(v) & np.isfinite(h)
        start = good & (v == 0) & ~np.isfinite(zero)
        zero = np.where(start, h, zero)
        cross = good & (prev * v < 0) & (h > alt)
        with np.errstate(invalid="ignore", divide="ignore"):
            point = np.where(
                np.isfinite(zero), zero, alt - prev * (h - alt) / (v - prev)
            )
        high = np.where(cross & (prev > 0), point, high)
        low = np.where(cross & ~np.isfinite(low), point, low)
        keep = good & (v == 0)
        prev = np.where(keep, prev, np.where(good, v, np.nan))
        alt = np.where(keep, alt, np.where(good, h, np.nan))
        zero = np.where(keep, zero, np.nan)
    return high, low


def rotation(u, v, c, s):
    return u * c - v * s, v * c + u * s


def mid(a, axis=0):
    a = np.moveaxis(a, axis, 0)
    return np.moveaxis((a[:-1] + a[1:]) * 0.5, 0, axis)


def parcels(p, t, td, kind="surface"):
    from metpy import calc as mp
    from metpy.units import units

    fun = {
        "surface": mp.surface_based_cape_cin,
        "mixed": mp.mixed_layer_cape_cin,
        "unstable": mp.most_unstable_cape_cin,
    }[kind]
    if not np.isfinite([p, t, td]).all() or np.any(np.diff(p) >= 0):
        return np.nan, np.nan
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            return tuple(
                x.m_as("J/kg")
                for x in fun(
                    p * units.hPa, t * units.degC, np.minimum(td, t) * units.degC
                )
            )
    except (ValueError, IndexError, RuntimeError):
        return np.nan, np.nan


def read(d, i, k):
    v = d[k]
    if np.prod(v.shape[1:]) > 12_000_000:
        raise ValueError("Choose a smaller regional subset")
    return np.ma.filled(v[i].astype(float), np.nan)


def refl(g, keys):
    if "REFL_10CM" in keys:
        a = g("REFL_10CM")
        return (a.max(axis=0) if a.ndim == 3 else a), "Native REFL_10CM"
    p = g("P") + g("PB")
    q = np.maximum(g("QVAPOR"), 0)
    rho = (
        p / (287.05 * (300 + g("T")) * (p / 1e5) ** (2 / 7)) * (1 + q) / (1 + q / 0.622)
    )
    power = 0
    for key, density, n0, dielectric in (
        ("QRAIN", 1000, 8e6, 1),
        ("QSNOW", 100, 2e7, 0.224),
        ("QGRAUP", 400, 4e6, 0.224),
    ):
        water = rho * np.maximum(g(key), 0)
        power += (
            720e18
            * dielectric
            * (density / 1000) ** 2
            * n0
            * (water / (np.pi * density * n0)) ** 1.75
        )
    return 10 * np.log10(
        np.maximum(0.001, power.max(axis=0))
    ), "Bulk approximation · dry ice, fixed intercepts"


def at(frames, n, hours):
    target = datetime.strptime(frames[n][2], "%Y-%m-%d_%H:%M:%S") - timedelta(
        hours=hours
    )
    return next(
        (f for f in frames if f[2] == target.strftime("%Y-%m-%d_%H:%M:%S")), None
    )


def increment(frames, n, h1, h2):
    a, b = (at(frames, n, h) for h in (h1, h2))
    if a is None or b is None:
        return None
    prev = None
    for f in frames:
        if b[2] <= f[2] <= a[2]:
            x, y, total = view.field(f, "rain")
            if prev is None:
                base = total
                first = x, y
            else:
                if not (np.allclose(first[0], x) and np.allclose(first[1], y)):
                    raise ValueError("Fixed grids required")
                total = np.where(total >= prev, total, np.nan)
            prev = total
    return prev - base


def layer(frames, n, k):
    if k not in SPECS or not 0 <= n < len(frames):
        raise ValueError("Invalid product or frame")
    frame = frames[n]
    missing = catalog(frame)[k]["missing"]
    if missing:
        raise ValueError("Requires " + ", ".join(missing))
    path, i, utc, _ = frame
    extra = {}
    note = ""
    barbs = None
    with nc.Dataset(path) as d:

        @lru_cache(None)
        def g(key):
            return read(d, i, key)

        lat, lon = g("XLAT"), g("XLONG")
        if lat.size > 600000:
            raise ValueError("Select a regional subset (600,000 cells maximum)")
        keys = set(d.variables)
        optional = optional_sources(d)
        if not optional["native"]:
            keys.discard("REFL_10CM")
        if set(SURF.split()) <= keys and not k.startswith(("upper", "front")):
            barbs = rotation(g("U10"), g("V10"), g("COSALPHA"), g("SINALPHA"))
        if k in view.REQUIRED:
            a = view.field(frame, k)[2]
        elif k in ("basic", "trail", "fog"):
            if "PSFC" in keys and "HGT" in keys and "T2" in keys:
                tv = g("T2") * (1 + 0.61 * g("Q2") if "Q2" in keys else 1)
                extra["Approx MSLP · hPa"] = (
                    g("PSFC")
                    * 0.01
                    * np.exp(9.81 * g("HGT") / (287.05 * (tv + 0.00325 * g("HGT"))))
                )
                note = "MSLP estimated from surface air and terrain"
            for key, label in [
                ("temperature", "T2 · °C"),
                ("dewpoint", "Td · °C"),
                ("humidity", "RH · %"),
                ("pbl", "PBL · m"),
            ]:
                if set(view.REQUIRED[key]) <= keys:
                    extra[label] = view.field(frame, key)[2]
            if k == "fog":
                a = np.clip(extra["RH · %"], 0, 100)
                note = "Humidity guidance only · " + note
                if optional["visibility"]:
                    extra["Visibility · m"] = g(optional["visibility"])
            else:
                a = increment(frames, n, 0, 3 if k == "basic" else 1)
                if a is None:
                    a = np.full_like(lat, np.nan)
                    note = "Rain unavailable · missing earlier output. " + note
                if k == "trail":
                    for j in (1, 2):
                        prior = increment(frames, n, j, j + 1)
                        if prior is not None:
                            extra[f"Previous hour −{j} · mm"] = prior
                    if optional["ic"] and optional["cg"]:
                        extra["Flashes/s"] = g("CG_FLASHRATE") + g("IC_FLASHRATE")
                    else:
                        note += " · lightning unavailable"
                    if {"MU", "MUB", "DNW", "QVAPOR"} <= keys and (
                        not getattr(d, "HYBRID_OPT", 0) or {"C1H", "C2H"} <= keys
                    ):
                        extra["PW · mm"] = water(g, keys)
                    if {"P", "PB", "CLDFRA"} <= keys:
                        for band in ("low", "middle", "high"):
                            extra[band + " cloud · %"] = cloud(g, band)
        elif k == "maximum":
            a = np.zeros_like(lat)
            for previous in frames[: n + 1]:
                a = np.maximum(a, view.field(previous, "wind")[2] * KT)
        elif k in ("visibility", "waves", "gust", "edr"):
            a = g(optional[k]) * (KT if k == "gust" else 1)
            a = np.where(a >= 0, a, np.nan)
            if k == "edr":
                a = a.max(axis=0)
                note = "Model EDR · cause unspecified"
        elif k == "lightning":
            a = g("IC_FLASHRATE") + g("CG_FLASHRATE")
        elif k == "pw":
            a = water(g, keys)
        elif k in ("low", "middle", "high"):
            a = cloud(g, k)
        elif k in ("reflectivity", "tracks"):
            a, note = refl(g, keys)
        elif k in SHEAR:
            z = mid(g("PH") + g("PHB")) / 9.81 - g("HGT")
            du = interpolate(z, mid(g("U"), 2), SHEAR[k]) - g("U10")
            dv = interpolate(z, mid(g("V"), 1), SHEAR[k]) - g("V10")
            a = np.hypot(du, dv) * KT
            barbs = rotation(du, dv, g("COSALPHA"), g("SINALPHA"))
            note = "Barbs show vector difference"
        else:
            p = (g("P") + g("PB")) / 100
            t = (g("T") + 300) * (p / 1000) ** (2 / 7) - 273.15
            if k in ("freezing", "lowest"):
                z = mid(g("PH") + g("PHB")) / 9.81
                top, low = freezing(t, z)
                a = top / 0.3048 if k == "freezing" else low - g("HGT")
                if "HGT" in keys:
                    extra["Highest · m AGL"] = top - g("HGT")
                    extra["Lowest · m AGL"] = low - g("HGT")
                note = "Blank where no resolved crossing"
            elif k in ("cape", "cin", "combined"):
                stride = max(1, math.ceil(math.sqrt(lat.size / 144)))
                a, b = energy(frame, stride)
                if k == "cin":
                    a = b
                else:
                    extra["CIN · J/kg"] = b
                note = f"Surface parcel · nearest sample every {stride} cells"
                if k == "combined":
                    extra["Peak · dBZ"], method = refl(g, keys)
                    note += " · " + method
            else:
                level = int(k[5:])
                z = mid(g("PH") + g("PHB")) / 9.81

                def isobar(x):
                    return interpolate(-np.log(p), x, -np.log(level))

                temp = isobar(t)
                u = isobar(mid(g("U"), 2))
                v = isobar(mid(g("V"), 1))
                barbs = rotation(u, v, g("COSALPHA"), g("SINALPHA"))
                extra["Height · m"] = isobar(z)
                extra["Temperature · °C"] = temp
                rh = np.clip(
                    view.moisture(isobar(g("QVAPOR")), level * 100, temp), 0, 100
                )
                if k.startswith("front"):
                    from metpy.calc import frontogenesis
                    from metpy.units import units

                    scale = g("MAPFAC_M")
                    a = (
                        frontogenesis(
                            (temp + 273.15) * (1000 / level) ** (2 / 7) * units.K,
                            u * units("m/s"),
                            v * units("m/s"),
                            dx=float(d.DX) * units.m,
                            dy=float(d.DY) * units.m,
                            parallel_scale=scale,
                            meridional_scale=scale,
                        ).magnitude
                        * 1.08e9
                    )
                    extra["RH · %"] = rh
                else:
                    a = rh
        if barbs is not None:
            u, v = barbs
            speed = np.hypot(u, v)
            extra["Shear · kt" if k in SHEAR else "Wind · kt"] = speed * KT
            extra["From · °"] = np.where(
                speed > 0.01, np.degrees(np.arctan2(-u, -v)) % 360, np.nan
            )
            barbs = (
                (g("U10"), g("V10"))
                if not k.startswith(("upper", "front")) and k not in SHEAR
                else (
                    (du, dv)
                    if k in SHEAR
                    else (isobar(mid(g("U"), 2)), isobar(mid(g("V"), 1)))
                )
            )
        if not np.isfinite(a).any() and k not in ("basic", "trail"):
            note = "No resolved values at this time · " + note
        if a.shape != lat.shape:
            raise ValueError("Expected 2D mass grid")
        return lon, lat, a, extra, barbs, note


def cloud(g, k):
    p = g("P") + g("PB")
    mask = {"low": p >= 80000, "middle": (p >= 45000) & (p < 80000), "high": p < 45000}[
        k
    ]
    return np.where(
        mask.any(axis=0), np.where(mask, g("CLDFRA"), 0).max(axis=0) * 100, np.nan
    )


def water(g, keys):
    mass = g("MU") + g("MUB")
    if {"C1H", "C2H"} <= keys:
        mass = g("C1H")[:, None, None] * mass + g("C2H")[:, None, None]
    dp = -g("DNW")[:, None, None] * mass
    return np.where(
        (dp > 0).all(axis=0),
        (np.maximum(g("QVAPOR"), 0) * dp).sum(axis=0) / 9.81,
        np.nan,
    )


@lru_cache(3)
def energy(frame, stride):
    with nc.Dataset(frame[0]) as d:

        def g(k):
            return read(d, frame[1], k)

        p = (g("P") + g("PB")) / 100
        t = (g("T") + 300) * (p / 1000) ** (2 / 7) - 273.15
        td = view.moisture(g("QVAPOR"), p * 100)
        ps = g("PSFC") / 100
        ts = g("T2") - 273.15
        ds = view.moisture(g("Q2"), ps * 100)
        ny, nx = ps.shape
        yy, xx = [np.arange(0, m, stride) for m in (ny, nx)]
        small = np.array(
            [
                [
                    parcels(
                        *[
                            np.r_[s[j, i], a[:, j, i]]
                            for s, a in ((ps, p), (ts, t), (ds, td))
                        ]
                    )
                    for i in xx
                ]
                for j in yy
            ]
        )
        return small[
            np.ix_(
                *[
                    np.abs(np.arange(m)[:, None] - v).argmin(axis=1)
                    for m, v in ((ny, yy), (nx, xx))
                ]
            )
        ].transpose(2, 0, 1)


@lru_cache(6)
def cached(frames, n, k):
    return layer(frames, n, k)


def probe(frames, n, k, lat=None, lon=None, x=None, y=None):
    with lock:
        lons, lats, a, extra, _, note = cached(tuple(frames), n, k)
        if (x is None) != (y is None):
            raise ValueError("Supply both grid indices")
        if x is None or y is None:
            if (
                lat is None
                or lon is None
                or not -90 <= lat <= 90
                or not -180 <= lon <= 180
            ):
                raise ValueError("Supply geographic coordinates")
            d = (
                np.sin(np.deg2rad(lats - lat) / 2) ** 2
                + np.cos(np.deg2rad(lat))
                * np.cos(np.deg2rad(lats))
                * np.sin(np.deg2rad(lons - lon) / 2) ** 2
            )
            y, x = np.unravel_index(np.nanargmin(d), d.shape)
            distance = float(12742 * np.arcsin(np.sqrt(np.clip(d[y, x], 0, 1))))
        else:
            distance = None
        if not 0 <= x < a.shape[1] or not 0 <= y < a.shape[0]:
            raise ValueError("Outside grid")
        title, unit = SPECS[k][:2]
        values = {
            name: float(arr[y, x]) if np.isfinite(arr[y, x]) else None
            for name, arr in {title + " · " + unit: a, **extra}.items()
        }
        return dict(
            lat=float(lats[y, x]),
            lon=float(lons[y, x]),
            x=int(x),
            y=int(y),
            utc=frames[n][2],
            values=values,
            distance_km=distance,
            method=note,
        )


def storm_paths(frames, n):
    from scipy.ndimage import label, center_of_mass

    paths = []
    for index in range(max(0, n - 5), n + 1):
        f = frames[index]
        with nc.Dataset(f[0]) as ds:
            a, _ = refl(
                lambda name: read(ds, f[1], name),
                set(ds.variables)
                if optional_sources(ds)["native"]
                else set(ds.variables) - {"REFL_10CM"},
            )
            km = float(getattr(ds, "DX", 0)) / 1000
        labels, count = label(a >= 35)
        ids = np.flatnonzero(np.bincount(labels.ravel())[1:] >= 3)[:100] + 1
        used = set()
        for y, x in center_of_mass(a >= 35, labels, ids):
            options = [
                (math.hypot(x - row[-1][0], y - row[-1][1]), j)
                for j, row in enumerate(paths)
                if j not in used and row[-1][2] == index - 1
            ]
            distance, j = min(options, default=(np.inf, -1))
            if km > 0 and distance * km <= 90:
                paths[j].append((x, y, index))
                used.add(j)
            else:
                paths.append([(x, y, index)])
    return [np.array(row) for row in paths if row[-1][2] == n]


@lru_cache(2)
def borders(frame):
    from scipy.interpolate import LinearNDInterpolator

    with nc.Dataset(frame[0]) as d:
        x, y = [read(d, frame[1], k) for k in ("XLONG", "XLAT")]
    origin = x[x.shape[0] // 2, x.shape[1] // 2]
    wrap = lambda v: (v - origin + 180) % 360 - 180
    rows, cols = [
        np.unique(np.linspace(0, m - 1, min(m, 48)).astype(int)) for m in x.shape
    ]
    jj, ii = np.meshgrid(rows, cols, indexing="ij")
    grid = LinearNDInterpolator(
        np.c_[wrap(x[jj, ii]).ravel(), y[jj, ii].ravel()], np.c_[ii.ravel(), jj.ravel()]
    )
    lines = []
    for group in json.loads(
        Path(__file__).with_name("outlines.json").read_text()
    ).values():
        for line in group:
            coords = np.array(line)
            if coords.ndim != 2:
                continue
            z = grid(wrap(coords[:, 0]), coords[:, 1])
            if np.isfinite(z).any():
                lines.append(z)
    return lines


def render(frames, n, k, wind=True, contours=True):
    with lock:
        x, y, a, extra, uv, note = cached(tuple(frames), n, k)
        title, unit, cmap, lo, hi, _ = SPECS[k]
        ny, nx = a.shape
        fig = plt.figure(figsize=(9, 7), dpi=130)
        try:
            ax = fig.add_axes([0.07, 0.13, 0.78, 0.75])
            ax.set_facecolor("#e5edf1")
            args = dict(cmap=cmap, vmin=lo, vmax=hi)
            if k in ("basic", "trail", "fog", "shear01", "shear015", "shear06"):
                from matplotlib.colors import BoundaryNorm

                levels = (
                    [0.1, 0.5, 1, 2, 5, 10, 25, 50]
                    if k in ("basic", "trail")
                    else (
                        [70, 80, 90, 95, 98, 99, 100]
                        if k == "fog"
                        else [0, 5, 10, 15, 20, 25, 30, 40, 50, 60]
                    )
                )
                cm = plt.get_cmap(cmap).copy()
                cm = cm.with_extremes(under="#f2f6f8")
                args = dict(cmap=cm, norm=BoundaryNorm(levels, cm.N, extend="max"))
            im = ax.imshow(a, origin="lower", interpolation="nearest", **args)
            fig.colorbar(
                im, cax=fig.add_axes([0.885, 0.16, 0.022, 0.67]), extend="both"
            ).set_label(unit)
            if find_spec("scipy"):
                from matplotlib.collections import LineCollection

                ax.add_collection(
                    LineCollection(
                        borders(frames[0]), colors="#374b57", linewidths=0.75
                    )
                )
            if contours:
                for name, b in extra.items():
                    step, color = next(
                        (
                            (s, c)
                            for prefix, s, c in [
                                ("Approx", 4, "#324558"),
                                ("Height", 60, "#334354"),
                                ("Temperature", 5, "#cb4053"),
                                ("Peak", 10, "#442573"),
                                ("PW", 10, "#106557"),
                                ("Previous hour −1", 1, "#ee7711"),
                                ("Previous hour −2", 1, "#8659bc"),
                                ("Flashes", 1, "red"),
                                ("low cloud", 1, "#237985"),
                                ("middle cloud", 1, "#6c688a"),
                                ("high cloud", 1, "#4265b7"),
                            ]
                            if name.startswith(prefix)
                        ),
                        (None, None),
                    )
                    if step and np.isfinite(b).any():
                        levels = (
                            [0.1]
                            if name.startswith(("Previous", "Flashes"))
                            else [70]
                            if "cloud" in name
                            else [20, 35, 50]
                            if name.startswith("Peak")
                            else np.arange(
                                math.floor(np.nanmin(b) / step),
                                math.ceil(np.nanmax(b) / step) + 1,
                            )
                            * step
                        )
                        if len(levels) < 100:
                            cs = ax.contour(
                                b, levels=levels, colors=color, linewidths=0.85
                            )
                            if len(levels) > 1:
                                ax.clabel(cs, fontsize=7)
            if wind and uv is not None:
                step = max(1, math.ceil(max(a.shape) / 18))
                sl = np.s_[::step, ::step]
                yy, xx = np.indices(a.shape)
                ax.barbs(
                    xx[sl],
                    yy[sl],
                    uv[0][sl] * KT,
                    uv[1][sl] * KT,
                    length=5,
                    linewidth=0.65,
                    color="#192838",
                )
            if k == "tracks":
                for path in storm_paths(frames, n):
                    ax.plot(path[:, 0], path[:, 1], "-o", color="#211740", ms=4)
                note += " · candidate paths, last six frames"
            ax.set(xlim=(-0.5, nx - 0.5), ylim=(-0.5, ny - 0.5))
            tx = np.linspace(0, nx - 1, 5).astype(int)
            ty = np.linspace(0, ny - 1, 5).astype(int)
            ax.set_xticks(tx, [f"{v:.1f}°" for v in x[0, tx]])
            ax.set_yticks(ty, [f"{v:.1f}°" for v in y[ty, 0]])
            ax.tick_params(labelsize=9)
            fig.text(0.06, 0.935, title, weight="bold", size=15, color="#123949")
            fig.text(
                0.94, 0.94, frames[n][2].replace("_", " ") + " UTC", ha="right", size=10
            )
            fig.text(
                0.06,
                0.043,
                ("Synthetic example   " if frames[n][3] else "") + note,
                fontsize=9,
            )
            out = io.BytesIO()
            fig.savefig(out, format="png")
            left, bottom, w, h = ax.get_position().bounds
            return out.getvalue(), [left, 1 - bottom - h, w, h, nx, ny]
        finally:
            plt.close(fig)
