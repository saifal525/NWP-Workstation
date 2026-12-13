"""Map rendering, exact grid probes and point charts."""

from fastapi import Response
from pathlib import Path
import json
from . import products as p, charts


def register(app, select_frames):
    from fastapi import Depends

    @app.get("/viewer.js")
    def script():
        return Response(
            Path(__file__).with_name("viewer.js").read_bytes(),
            media_type="text/javascript",
        )

    @app.get("/products")
    def catalog(index: int = 0, frames=Depends(select_frames)):
        if not 0 <= index < len(frames):
            raise ValueError("Invalid frame")
        return p.catalog(frames[index])

    @app.get("/plan.png")
    def plan(
        product: str,
        index: int = 0,
        wind: bool = True,
        contours: bool = True,
        frames=Depends(select_frames),
    ):
        png, geometry = p.render(frames, index, product, wind, contours)
        return Response(
            png, media_type="image/png", headers={"X-Grid": json.dumps(geometry)}
        )

    @app.get("/probe")
    def probe(
        product: str,
        index: int = 0,
        x: int | None = None,
        y: int | None = None,
        lat: float | None = None,
        lon: float | None = None,
        frames=Depends(select_frames),
    ):
        return p.probe(frames, index, product, lat, lon, x, y)

    @app.get("/chart.png")
    def chart(
        kind: str,
        lat: float,
        lon: float,
        index: int = 0,
        top: int = 3000,
        reference: str = "AGL",
        parcel: str = "surface",
        temperature: float | None = None,
        dewpoint: float | None = None,
        frames=Depends(select_frames),
    ):
        if not 0 <= index < len(frames):
            raise ValueError("Invalid frame")
        if kind == "tephigram" and not p.find_spec("metpy"):
            raise ValueError("Install science profile")
        return Response(
            charts.plot(
                frames,
                index,
                lat,
                lon,
                kind,
                top,
                reference,
                parcel,
                temperature,
                dewpoint,
            ),
            media_type="image/png",
        )
