"""Mass-level WRF diagnostics from trusted native ARW history."""

import io
import numpy as np
from . import view


def nearest(x, y, lat, lon):
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("Coordinates out of range")
    h = (
        np.sin(np.radians(y - lat) / 2) ** 2
        + np.cos(np.radians(y))
        * np.cos(np.radians(lat))
        * np.sin(np.radians(x - lon) / 2) ** 2
    )
    return np.unravel_index(np.nanargmin(h), x.shape)


def column(frame, lat, lon):
    with view.lock, view.nc.Dataset(frame[0]) as d:
        i = frame[1]
        j, k = nearest(d["XLONG"][i], d["XLAT"][i], lat, lon)

        def v(name):
            return np.ma.filled(d[name][i, :, j, k].astype(float), np.nan)

        pressure = (v("P") + v("PB")) / 100
        theta = v("T") + 300
        temp = theta * (pressure / 1000) ** (287 / 1004.5) - 273.15
        dew = view.moisture(v("QVAPOR"), pressure * 100)
        height = (v("PH") + v("PHB")) / 9.81
        z = (height[1:] + height[:-1]) / 2
        w = v("W")
        fields = np.stack([pressure, z, temp, dew, theta, (w[1:] + w[:-1]) / 2], axis=1)
        if (
            not np.isfinite(fields).all()
            or np.any(np.diff(pressure) >= 0)
            or np.any(np.diff(z) <= 0)
        ):
            raise ValueError("Incomplete or unordered column")
        inversions = np.where(np.diff(temp) > 0)[0]
        return dict(
            utc=frame[2],
            latitude=float(d["XLAT"][i, j, k]),
            longitude=float(d["XLONG"][i, j, k]),
            fields=[
                "pressure_hPa",
                "height_m_MSL",
                "temperature_C",
                "dewpoint_C",
                "theta_K",
                "vertical_velocity_m_s",
            ],
            levels=fields.tolist(),
            warming_layers_m_MSL=[[float(z[n]), float(z[n + 1])] for n in inversions],
        )


def plot(frames, lat, lon, mode, index=0, end_lat=None, end_lon=None):
    if not 0 <= index < len(frames):
        raise ValueError("Invalid frame")
    with view.lock:
        if mode == "sounding":
            from metpy.plots import SkewT
            from metpy.units import units

            c = column(frames[index], lat, lon)
            p, z, t, td, _, _ = np.array(c["levels"]).T
            fig = view.plt.figure(figsize=(8, 8))
            try:
                sk = SkewT(fig)
                sk.plot(p * units.hPa, t * units.degC, "firebrick", label="Temperature")
                sk.plot(p * units.hPa, td * units.degC, "teal", label="Dew point")
                sk.plot_dry_adiabats()
                sk.plot_moist_adiabats()
                sk.ax.set(
                    xlim=(-45, 45),
                    ylim=(1050, 100),
                    title=f"{c['utc']} UTC • {c['latitude']:.2f}°N {c['longitude']:.2f}°E",
                )
                sk.ax.legend()
                return png(fig)
            finally:
                view.plt.close(fig)
        if mode == "time-height":
            if not 2 <= len(frames) <= 100:
                raise ValueError("Choose 2–100 frames")
            cols = [column(f, lat, lon) for f in frames]
            from datetime import datetime

            times = [datetime.strptime(f[2], "%Y-%m-%d_%H:%M:%S") for f in frames]
            x = [(t - times[0]).total_seconds() / 3600 for t in times]
            label = "Hours from " + frames[0][2] + " UTC"
        elif mode == "section" and end_lat is not None and end_lon is not None:
            if not -90 <= end_lat <= 90 or not -180 <= end_lon <= 180:
                raise ValueError("Invalid endpoint")
            x = np.linspace(0, 1, 41)
            delta = (end_lon - lon + 180) % 360 - 180
            cols = [
                column(
                    frames[index],
                    lat + (end_lat - lat) * a,
                    (lon + delta * a + 180) % 360 - 180,
                )
                for a in x
            ]
            if len({(c["latitude"], c["longitude"]) for c in cols}) < 2:
                raise ValueError("Section needs at least two distinct cells")
            label = f"Fraction of geographic transect • {frames[index][2]} UTC"
        else:
            raise ValueError("Use sounding, time-height or section with endpoint")
        arr = np.array([c["levels"] for c in cols])
        fig, ax = view.plt.subplots(figsize=(9, 5), layout="constrained")
        try:
            y = arr[:, :, 1].T
            m = ax.contourf(
                np.broadcast_to(x, y.shape),
                y,
                arr[:, :, 4].T,
                levels=30,
                cmap="viridis",
            )
            fig.colorbar(m, label="Potential temperature (K)")
            ax.set(
                xlabel=label,
                ylabel="Height above mean sea level (m)",
                title="WRF mass levels · nearest grid cells",
            )
            return png(fig)
        finally:
            view.plt.close(fig)


def png(fig):
    f = io.BytesIO()
    fig.savefig(f, format="png", dpi=140)
    return f.getvalue()
