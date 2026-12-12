"""Typed local interfaces. Online inventory and exact-recipe launch require opt-in."""

from mcp.server.mcpserver import MCPServer
from .core import Recipe, doctor, scores
from . import jobs, automation
from .schemas import Config, Rain

server = MCPServer("NWP Workstation")


@server.tool()
def plan_wrf(config: Config) -> dict:
    """Dry run a regional domain in metres. Estimates only, no model execution."""
    return Recipe(**config.model_dump()).plan()


@server.tool()
def domain_outline(config: Config) -> dict:
    """Get approximate regional nest outlines as longitude/latitude GeoJSON in degrees."""
    from .domain import preview

    return preview(Recipe(**config.model_dump()))


@server.tool()
def verify_precipitation(samples: Rain) -> dict:
    """Score paired interval totals in mm. Events are at or above threshold in mm."""
    return scores(**samples.model_dump())


@server.tool()
def get_system_capabilities() -> dict:
    """Check local installation indicators and disk space in GiB."""
    return doctor()


@server.tool()
def job_status(job_id: str) -> dict:
    """Read progress by 32 hexadecimal character job ID, without raw logs."""
    s = jobs.status(job_id)
    return {k: s[k] for k in ["id", "stage", "completed", "status"] if k in s}


from . import workflows


@server.tool()
def list_capabilities() -> dict:
    """List supported model, input source, products and units."""
    return workflows.capabilities()


@server.tool()
def generate_namelists(config: Config) -> dict:
    """Render WRF and WPS configuration for review with a placeholder geography path."""
    return workflows.configure(Recipe(**config.model_dump()))


@server.tool()
def list_jobs() -> dict:
    """List up to 100 recent job identifiers and stages without logs."""
    return dict(
        jobs=[
            {k: v for k, v in job.items() if k in ("id", "status", "stage")}
            for job in jobs.listing()
        ]
    )


@server.tool()
def diagnose_wrf_failure(job_id: str) -> dict:
    """Return possible causes from bounded local log tails. Never exports raw logs."""
    return workflows.diagnose(job_id)


@server.tool()
def experiment_report(job_id: str) -> dict:
    """Return experiment settings, elapsed seconds, completed stages and file count."""
    return workflows.report(job_id)


@server.tool()
def compare_experiments(first_id: str, second_id: str) -> dict:
    """Compare recipe parameters and execution statistics for two job identifiers."""
    return workflows.compare(first_id, second_id)


@server.tool()
def fit_domain(
    config: Config, west: float, south: float, east: float, north: float
) -> dict:
    """Fit the outer domain to a regional bounding box in degrees. Inspect preview before running."""
    from .planning import from_bounds

    return from_bounds(Recipe(**config.model_dump()), west, south, east, north)


import os

if os.getenv("NWP_ONLINE") == "1":

    @server.tool()
    def check_gfs(config: Config, latest: bool = False) -> dict:
        """Check NOAA file sizes for exact or recent UTC cycles using online HTTP HEAD requests."""
        from .planning import availability

        return availability(Recipe(**config.model_dump()), latest)


import importlib.util

if importlib.util.find_spec("netCDF4") and importlib.util.find_spec("matplotlib"):

    @server.tool()
    def compare_rain(
        left: str, right: str, valid: str, hours: int = 3, domain: int = 1
    ) -> dict:
        """Compare interval totals in mm at UTC YYYY-MM-DD_HH:MM:SS on matching grids."""
        from .comparison import rain_pair

        return rain_pair(left, right, valid, hours, domain)

    @server.tool()
    def extract_point_forecast(
        job_id: str,
        lat: float,
        lon: float,
        product: str = "temperature",
        domain: int = 1,
    ) -> dict:
        """Nearest cell series. Degrees north/east. Check distance in km and product units."""
        from .view import point

        return dict(
            units=workflows.capabilities()["units"][product],
            series=point(workflows.output_frames(job_id, domain), lat, lon, product),
        )

    @server.tool()
    def generate_weather_map(
        job_id: str, index: int, product: str = "temperature", domain: int = 1
    ) -> dict:
        """Write a PNG to the job plots directory for a zero-based frame and one-based domain."""
        return workflows.save_map(job_id, domain, index, product)

    @server.tool()
    def atmospheric_profile(
        job_id: str, lat: float, lon: float, index: int = 0, domain: int = 1
    ) -> dict:
        """Extract WRF mass levels in hPa, metres MSL, Celsius, K and m/s. Coordinates in degrees."""
        from .profiles import column

        frames = workflows.output_frames(job_id, domain)
        if not 0 <= index < len(frames):
            raise ValueError("Invalid frame")
        return column(frames[index], lat, lon)


if automation.enabled():

    @server.tool()
    def run_approved_wrf(config: Config) -> dict:
        """Spend one operator authorization on an exact WRF recipe. Returns queued job ID."""
        return automation.launch(Recipe(**config.model_dump()))

    @server.tool()
    def cancel_approved_wrf(job_id: str) -> dict:
        """Request cancellation of the approved active WRF job by hexadecimal ID."""
        return automation.stop(job_id)
