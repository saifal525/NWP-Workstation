"""Analytic teaching fields. No observations or numerical forecasts."""

from . import view
import numpy as np


def create(path):
    view.demo(path)
    with view.nc.Dataset(path, "a") as d:
        d.DX = 14000.0
        d.DY = 15500.0
        d.createDimension("level", 24)
        d.createDimension("edge", 25)
        d.createDimension("ys", 66)
        d.createDimension("xs", 82)

        def add(name, units, shape="yx"):
            dims = {
                "y": "south_north",
                "x": "west_east",
                "z": "level",
                "e": "edge",
                "u": "xs",
                "v": "ys",
            }
            var = d.createVariable(
                name,
                "f4",
                ("Time",) + tuple(dims[a] for a in shape),
                zlib=True,
                complevel=1,
            )
            var.units = units

        for name, u in zip(
            "U10 V10 Q2 PSFC HGT COSALPHA SINALPHA PBLH MU MUB MAPFAC_M".split(),
            ["m s-1", "m s-1", "kg kg-1", "Pa", "m", "1", "1", "m", "Pa", "Pa", "1"],
        ):
            add(name, u)
        for name, u in zip(
            "P PB T QVAPOR CLDFRA REFL_10CM".split(),
            ["Pa", "Pa", "K", "kg kg-1", "1", "dBZ"],
        ):
            add(name, u, "zyx")
        for name in ("PH", "PHB", "W"):
            add(name, "m s-1" if name == "W" else "m2 s-2", "eyx")
        add("U", "m s-1", "zyu")
        add("V", "m s-1", "zvx")
        add("DNW", "1", "z")
        edge = (np.linspace(0, 1, 25) ** 1.55 * 16000)[:, None, None]
        z = (edge[1:] + edge[:-1]) / 2
        for i in range(9):
            y, x = d["XLAT"][i].data, d["XLONG"][i].data
            storm = np.exp(-((x + 103 - i) ** 2 / 3 + (y - 38 - 0.2 * i) ** 2 / 2))
            terrain = 150 + 700 * np.exp(-((x + 104) ** 2 + (y - 39) ** 2) / 6)
            ps = 101300 * np.exp(-terrain / 8500) - 950 * storm
            t = d["T2"][i].data
            temp = np.maximum(t - 2 - 0.0068 * z, 211)
            u = 3 + 0.8 * (y - 38) + storm * 6
            v = 4 * np.sin(x + i * 0.2)
            p = ps * np.exp(-z / 8000)
            q = 0.011 * (0.72 + 0.28 * storm)
            vals = dict(
                U10=u,
                V10=v,
                Q2=q,
                PSFC=ps,
                HGT=terrain,
                COSALPHA=1,
                SINALPHA=0,
                PBLH=450 + 1100 * (1 - storm),
                MU=0,
                MUB=ps - 13000,
                MAPFAC_M=1,
                P=0,
                PB=p,
                T=temp * (100000 / p) ** (2 / 7) - 300,
                QVAPOR=q * np.exp(-z / 2200),
                CLDFRA=storm * np.exp(-(((z - 3000) / 4000) ** 2)),
                REFL_10CM=78 * storm * np.exp(-(((z - 1800) / 4500) ** 2)) - 20,
                PH=0,
                PHB=9.81 * (terrain + edge),
                W=storm * np.sin(edge / 16000 * np.pi),
                U=np.pad(u + z * 0.003, ((0, 0), (0, 0), (0, 1)), mode="edge"),
                V=np.pad(v + z * 0.0015, ((0, 0), (0, 1), (0, 0)), mode="edge"),
                DNW=np.diff(np.exp(-edge.ravel() / 8000)) / (1 - np.exp(-2)),
            )
            for name, value in vals.items():
                d[name][i] = np.broadcast_to(value, d[name].shape[1:])
