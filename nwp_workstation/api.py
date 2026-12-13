from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Body, Response, Request
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .core import Recipe, scores, doctor
from . import jobs, view, automation, workflows
import os
from .schemas import Config, Rain


def create(data, domain=1):
    frames = view.timeline(data, domain)
    app = FastAPI(
        title="NWP Workstation", version="0.2.0a1", docs_url=None, redoc_url=None
    )
    from .routes2d import register
    from .products import chart_types

    register(app, frames)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def local(request: Request, call_next):
        if (
            request.headers.get("origin")
            not in (None, str(request.base_url).rstrip("/"))
            or request.headers.get("sec-fetch-site") == "cross-site"
        ):
            return JSONResponse({"detail": "Same origin required"}, 403)
        if (
            request.method == "POST"
            and request.headers.get("content-type", "").split(";")[0]
            != "application/json"
        ):
            return JSONResponse({"detail": "JSON required"}, 415)
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": str(exc)}, 422)

    @app.exception_handler(IndexError)
    @app.exception_handler(TypeError)
    @app.exception_handler(KeyError)
    async def absent(request, exc):
        return JSONResponse(
            {"detail": "Check input variables, units and required configuration."}, 422
        )

    @app.exception_handler(OSError)
    async def failed(request, exc):
        return JSONResponse(
            {"detail": "Cannot read data or reach the configured local service."}, 503
        )

    @app.get("/", response_class=HTMLResponse)
    def home():
        return Path(__file__).with_name("index.html").read_text(encoding="utf8")

    @app.get("/outlines")
    def outlines():
        return Response(
            Path(__file__).with_name("outlines.json").read_bytes(),
            media_type="application/json",
        )

    @app.get("/capabilities")
    def capabilities():
        return dict(
            times=[f[2] for f in frames],
            synthetic=all(f[3] for f in frames),
            vertical=view.has_profile(frames[0]),
            charts=chart_types(frames[0]),
            products=view.products(frames[0]),
            units=workflows.capabilities()["units"],
            system=doctor(),
            approved=automation.enabled(),
            local_ai=bool(os.getenv("NWP_AI_MODEL")),
        )

    @app.get("/map")
    def chart(
        index: int = 0,
        product: Literal[
            "rain", "temperature", "wind", "humidity", "pressure", "dewpoint", "pbl"
        ] = "temperature",
    ):
        if not 0 <= index < len(frames):
            raise ValueError("Invalid time index")
        return Response(view.render(frames[index], product), media_type="image/png")

    @app.get("/point")
    def point(
        lat: float,
        lon: float,
        product: Literal[
            "rain", "temperature", "wind", "humidity", "pressure", "dewpoint", "pbl"
        ] = "temperature",
    ):
        return view.point(frames, lat, lon, product)

    @app.get("/profile")
    def profile(lat: float, lon: float, index: int = 0):
        from .profiles import column

        if not 0 <= index < len(frames):
            raise ValueError("Invalid frame")
        return column(frames[index], lat, lon)

    @app.get("/vertical")
    def vertical(
        lat: float,
        lon: float,
        mode: Literal["sounding", "time-height", "section"],
        index: int = 0,
        end_lat: float | None = None,
        end_lon: float | None = None,
    ):
        from .profiles import plot

        return Response(
            plot(frames, lat, lon, mode, index, end_lat, end_lon),
            media_type="image/png",
        )

    @app.post("/bounds")
    def bounds(config: Config, west: float, south: float, east: float, north: float):
        from .planning import from_bounds

        return from_bounds(Recipe(**config.model_dump()), west, south, east, north)

    @app.post("/plan")
    def plan(config: Config):
        return Recipe(**config.model_dump()).plan()

    @app.post("/domain")
    def domain(config: Config):
        from .domain import preview

        return preview(Recipe(**config.model_dump()))

    @app.post("/configure")
    def configure(config: Config):
        return workflows.configure(Recipe(**config.model_dump()))

    if os.getenv("NWP_AI_MODEL"):

        @app.post("/suggest")
        def suggest(question: str = Body(embed=True, max_length=4000)):
            from .assistant import suggest as ask

            return ask(question)

    @app.post("/verify")
    def verify(samples: Rain):
        return scores(**samples.model_dump())

    @app.get("/compare-rain")
    def compare_rain(
        left: str, right: str, valid: str, hours: int = 3, domain: int = 1
    ):
        from .comparison import rain_pair

        return rain_pair(left, right, valid, hours, domain)

    @app.get("/jobs")
    def listing():
        return jobs.listing()

    @app.get("/jobs/{key}/report")
    def report(key: str):
        return workflows.report(key)

    @app.get("/jobs/{key}/diagnose")
    def diagnose(key: str):
        return workflows.diagnose(key)

    @app.get("/jobs/{key}")
    def status(key: str):
        return jobs.status(key)

    @app.post("/jobs/{key}/cancel")
    def cancel(key: str):
        return jobs.cancel(key)

    if automation.enabled():

        @app.post("/jobs", status_code=202)
        def submit(config: Config):
            return automation.launch(Recipe(**config.model_dump()))

    return app
