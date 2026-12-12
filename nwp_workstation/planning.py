"""Bounded regional design. All operations except availability() are offline."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from math import radians, pi, sin, cos, tan, log, ceil, copysign
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from .gfs import sources


def from_bounds(r, west, south, east, north):
    if not (
        -89 <= south < north <= 89
        and -180 <= west <= 180
        and -180 <= east <= 180
        and 0 < (east - west) % 360 < 150
    ):
        raise ValueError("Use a regional box west, south, east, north in degrees")
    width = (east - west) % 360
    c = replace(
        r,
        lat=(north + south) / 2,
        lon=(west + width / 2 + 180) % 360 - 180,
        nx=61,
        ny=61,
    )
    proj = c.plan()["projection"]
    phi = radians(c.lat)

    def project(l, t):
        radius = 6370000
        a = radians(t)
        b = radians(l)
        if proj == "mercator":
            k = radius * cos(phi)
            return k * b, k * log(tan(pi / 4 + a / 2) / tan(pi / 4 + phi / 2))
        if proj == "polar":
            s = copysign(1, phi)
            k = radius * (1 + sin(pi / 3))
            rho = k * tan(pi / 4 - s * a / 2)
            return rho * sin(b), s * (k * tan(pi / 4 - abs(phi) / 2) - rho * cos(b))
        n = sin(phi)
        rho0 = radius * cos(phi) / n
        rho = rho0 * (tan(pi / 4 + phi / 2) / tan(pi / 4 + a / 2)) ** n
        return rho * sin(n * b), rho0 - rho * cos(n * b)

    coords = [
        project(i * width / 128, lat) for i in range(-64, 65) for lat in (south, north)
    ]

    def points(axis):
        cells = ceil(max(abs(x[axis]) for x in coords) / c.spacing[0]) + 8
        return max(55, 6 * ceil(cells / 3) + 1)

    result = replace(c, nx=points(0), ny=points(1))
    if max(result.nx, result.ny) > 401:
        raise ValueError("Increase outer spacing or reduce bounds")
    return result.plan()


def availability(r, latest=False):
    """Probe exact GFS filenames with HEAD. No download or automatic substitution."""
    now = datetime.now(timezone.utc)
    first = now.replace(hour=now.hour // 6 * 6, minute=0, second=0, microsecond=0)
    for back in range(8 if latest else 1):
        test = (
            replace(
                r, start=(first - timedelta(hours=6 * back)).strftime("%Y-%m-%dT%HZ")
            )
            if latest
            else r
        )
        total = 0
        try:
            for url in sources(test).values():
                with urlopen(Request(url, method="HEAD"), timeout=12) as response:
                    size = int(response.headers.get("Content-Length", "0"))
                    if not size:
                        raise ValueError("GFS size unavailable")
                    total += size
        except HTTPError as e:
            if e.code == 404 and latest:
                continue
            if e.code == 404:
                return dict(state="missing", cycle=test.start)
            raise ValueError(
                "Availability unconfirmed. Provider returned " + str(e.code)
            ) from e
        except OSError as e:
            raise ValueError("Network error. Availability unconfirmed.") from e
        return dict(
            state="listed",
            cycle=test.start,
            bytes=total,
            files=list(sources(test)),
            warning="Headers only. GRIB fields are unverified.",
        )
    return dict(state="missing", cycles_checked=8)
