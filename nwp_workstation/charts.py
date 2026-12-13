"""Forecast point plots. No model or network session required."""

import io
from datetime import datetime
import numpy as np
from .products import KT, mid, rotation, parcels
from . import view, profiles


def sample(f, lat, lon):
    path, i, *_ = f
    with view.nc.Dataset(path) as d:
        y, x = profiles.nearest(d["XLONG"][i], d["XLAT"][i], lat, lon)

        def val(k):
            return float(d[k][i, y, x])

        def col(k):
            return np.asarray(d[k][i, :, y, x], float)

        c, s = val("COSALPHA"), val("SINALPHA")
        u, v = rotation(
            mid(np.asarray(d["U"][i, :, y, x : x + 2]), 1).ravel(),
            mid(np.asarray(d["V"][i, :, y : y + 2, x]), 1).ravel(),
            c,
            s,
        )
        us, vs = rotation(val("U10"), val("V10"), c, s)
        p = (col("P") + col("PB")) / 100
        t = (col("T") + 300) * (p / 1000) ** (2 / 7) - 273.15
        q = col("QVAPOR")
        z = mid(col("PH") + col("PHB")) / 9.81
        if np.any(np.diff(z) <= 0) or np.any(np.diff(p) >= 0):
            raise ValueError("Invalid vertical ordering")
        ps = val("PSFC")
        ts = val("T2") - 273.15
        qs = val("Q2")
        if any(key in d.variables and val(key) > 0 for key in ("I_RAINC", "I_RAINNC")):
            raise ValueError("Unsupported rain counters")
        surface = [
            ts,
            view.moisture(qs, ps),
            view.moisture(qs, ps, ts),
            ps / 100,
            val("RAINC") + val("RAINNC"),
            us * KT,
            vs * KT,
            val("HGT"),
        ]
        return (
            np.array(surface),
            np.array(
                [
                    z,
                    p,
                    t,
                    view.moisture(q, p * 100),
                    view.moisture(q, p * 100, t),
                    u * KT,
                    v * KT,
                ]
            ),
            val("XLAT"),
            val("XLONG"),
        )


def plot(
    frames,
    n,
    lat,
    lon,
    kind,
    top=3000,
    reference="AGL",
    parcel="surface",
    temperature=None,
    dewpoint=None,
):
    if (
        not 0 <= n < len(frames)
        or top not in (1000, 3000, 5000, 0)
        or reference not in ("AGL", "MSL")
        or parcel not in ("surface", "mixed", "unstable")
    ):
        raise ValueError("Invalid chart options")
    with view.lock:
        s, a, y, x = sample(frames[n], lat, lon)
        fig = view.plt.figure(figsize=(10, 7), layout="constrained")
        try:
            fig.suptitle(
                f"{kind.title()}    •    {y:.3f}°, {x:.3f}°    •    {frames[n][2]} UTC",
                color="#103a52",
            )
            if kind == "tephigram":
                tephi(fig, s, a, parcel, temperature, dewpoint)
            elif kind in ("meteogram", "time-section"):
                if len(frames) < 2:
                    raise ValueError("Requires multiple forecast times")
                rows = [sample(f, lat, lon) for f in frames]
                times = [datetime.strptime(f[2], "%Y-%m-%d_%H:%M:%S") for f in frames]
                hours = np.array(
                    [(dt - times[0]).total_seconds() / 3600 for dt in times]
                )
                if kind == "meteogram":
                    axes = fig.subplots(5, sharex=True)
                    t, td, rh, p, r, u, v, _ = np.array([row[0] for row in rows]).T
                    axes[0].plot(hours, t, "o-", color="#b84225", label="Temperature")
                    axes[0].plot(hours, td, "o-", color="#00796b", label="Dew point")
                    axes[0].legend(ncol=2)
                    axes[1].plot(hours, rh, color="#227960")
                    axes[2].plot(hours, p, color="#173e66")
                    axes[3].bar(hours, r, width=np.min(np.diff(hours)) * 0.7)
                    axes[4].barbs(hours, hours * 0, u, v)
                    upper = np.array(
                        [
                            [
                                np.interp(
                                    850,
                                    row[1][1][::-1],
                                    w[::-1],
                                    left=np.nan,
                                    right=np.nan,
                                )
                                for w in row[1][5:]
                            ]
                            for row in rows
                        ]
                    )
                    axes[4].barbs(hours, hours * 0 + 1, *upper.T)
                    axes[4].set(
                        yticks=[0, 1], yticklabels=["10 m", "850 hPa"], ylim=(-0.6, 1.6)
                    )
                    for ax, label in zip(
                        axes, ["°C", "RH %", "PSFC hPa", "Total mm", "Wind kt"]
                    ):
                        ax.set_ylabel(label)
                        ax.grid(alpha=0.2)
                        ax.axvline(hours[n], color="orange")
                    ax = axes[-1]
                else:
                    ax = fig.subplots()
                    ceiling = top or max(
                        row[1][0, -1] - (row[0][-1] if reference == "AGL" else 0)
                        for row in rows
                    )
                    height = np.linspace(0, ceiling, 120)
                    data = []
                    for surface, profile, *_ in rows:
                        z = profile[0] - (surface[-1] if reference == "AGL" else 0)
                        data.append(
                            [
                                np.interp(
                                    height, z, profile[j], left=np.nan, right=np.nan
                                )
                                for j in (2, 4, 5, 6)
                            ]
                        )
                    t, rh, u, v = np.array(data).transpose(1, 2, 0)
                    if not np.isfinite(t).any():
                        raise ValueError("No model levels in selected height range")
                    fig.colorbar(
                        ax.contourf(
                            hours,
                            height,
                            np.clip(rh, 0, 100),
                            levels=[0, 70, 80, 90, 95, 98, 100],
                            cmap="Greens",
                        ),
                        label="RH %",
                    )
                    ax.clabel(
                        ax.contour(hours, height, t, colors="#953b27", linewidths=0.9),
                        fmt="%g °C",
                    )
                    step = max(1, len(rows) // 24)
                    ax.barbs(
                        hours[::step],
                        height[::9],
                        u[::9, ::step],
                        v[::9, ::step],
                        length=5,
                    )
                    ax.set_ylabel(f"Height · m {reference}   /   wind kt")
                ax.set_xlabel(f"Hours from {times[0]} UTC")
            else:
                raise ValueError("Unknown chart")
            out = io.BytesIO()
            fig.savefig(out, format="png", dpi=135)
            return out.getvalue()
        finally:
            view.plt.close(fig)


def tephi(fig, s, a, kind, tc, dc):
    from metpy.units import units
    from metpy import calc as mp

    p = np.r_[s[3], a[1]]
    t = np.r_[s[0], a[2]]
    td = np.r_[s[1], a[3]]
    scenario = tc is not None or dc is not None
    if tc is not None:
        t[0] = tc
    if dc is not None:
        td[0] = dc
    if not -110 <= td[0] <= t[0] <= 65 or np.any(np.diff(p) >= 0):
        raise ValueError("Check surface temperature and dew point")
    cape, cin = parcels(p, t, td, kind)
    ax = fig.subplots()

    def xy(c, h):
        phi = 300 * (np.log((c + 273.15) / 273.15) + (2 / 7) * np.log(1000 / h))
        return c + phi, phi - c

    for c in range(-100, 61, 10):
        ax.plot(*xy(c, np.array([1070, 70])), lw=0.5, color="#c4d2da")
        ax.plot([c - 120, c + 80], [c + 120, c - 80], lw=0.5, color="#c4d2da")
    for h in [1000, 925, 850, 700, 600, 500, 400, 300, 250, 200, 150, 100]:
        xx, yy = xy(np.arange(-110, 71), h)
        ax.plot(xx, yy, color="#73959c", lw=0.7)
        ax.text(-82, np.interp(-82, xx, yy), str(h), fontsize=8, clip_on=True)
    for values, label, color in [
        (t, "Temperature", "#c14336"),
        (td, "Dew point", "#008474"),
    ]:
        ax.plot(*xy(values, p), label=label, color=color, lw=2)
    pq = p * units.hPa
    tq = t * units.degC
    dq = np.minimum(t, td) * units.degC
    if kind == "mixed":
        pp, tt, dd = mp.mixed_parcel(pq, tq, dq, depth=100 * units.hPa)
        pq = np.r_[pp.magnitude, p[p < p[0] - 100]] * units.hPa
    elif kind == "unstable":
        pp, tt, dd, index = mp.most_unstable_parcel(pq, tq, dq, depth=300 * units.hPa)
        pq = pq[index:]
    else:
        tt, dd = tq[0], dq[0]
    path = mp.parcel_profile(pq, tt, dd).to("degC").magnitude
    ax.plot(*xy(path, pq.magnitude), "--", color="#593699", label=kind + " parcel")
    ax.set(
        xlim=(-90, 140),
        ylim=(-10, 240),
        aspect="equal",
        xlabel="T + 300 ln(θ / 273.15)",
        ylabel="300 ln(θ / 273.15) − T",
        title=("Scenario · " if scenario else "")
        + f"CAPE {cape:.0f}   CIN {cin:.0f} J/kg   •   isobars hPa",
    )
    ax.legend(loc="upper right")
