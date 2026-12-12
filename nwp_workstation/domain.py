"""Approximate spherical WPS preview, independent of model geography."""

from math import pi, radians, degrees, tan, atan, atan2, sin, cos, hypot, copysign


def preview(r):
    grids = r.plan()["grids"]
    phi = radians(r.lat)
    n = sin(phi) or 1.0
    F = cos(phi) * tan(pi / 4 + phi / 2) ** n / n
    radius = 6370000.0
    rho0 = radius * cos(phi) / n

    def inverse(x, y):
        if r.map_projection() == "mercator":
            from math import exp

            k = radius * cos(phi)
            return [
                r.lon + degrees(x / k),
                degrees(2 * atan(tan(pi / 4 + phi / 2) * exp(y / k)) - pi / 2),
            ]
        if r.map_projection() == "polar":
            sign = copysign(1, phi)
            k = radius * (1 + sin(pi / 3))
            dy = k * tan(pi / 4 - abs(phi) / 2) - sign * y
            return [
                r.lon + degrees(atan2(x, dy)),
                sign * degrees(pi / 2 - 2 * atan(hypot(x, dy) / k)),
            ]
        rho = copysign(hypot(x, rho0 - y), n)
        theta = atan2(x / rho, (rho0 - y) / rho)
        return [
            r.lon + degrees(theta / n),
            degrees(2 * atan((radius * F / rho) ** (1 / n)) - pi / 2),
        ]

    features = []
    for g in grids:
        w, h = [(v - 1) * g["dx"] / 2 for v in (r.nx, r.ny)]
        corners = [(-w, -h), (w, -h), (w, h), (-w, h), (-w, -h)]
        ring = [
            inverse(x + (u - x) * i / 16, y + (v - y) * i / 16)
            for (x, y), (u, v) in zip(corners, corners[1:])
            for i in range(16)
        ]
        # Keep a continuous longitude axis around the chosen meridian.
        features.append(
            dict(
                type="Feature",
                properties=g,
                geometry=dict(type="Polygon", coordinates=[ring + [ring[0]]]),
            )
        )
    return dict(type="FeatureCollection", features=features)
