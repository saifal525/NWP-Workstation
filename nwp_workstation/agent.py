"""Typed local interfaces. No credentials, network, shell or solver tools."""
from mcp.server.mcpserver import MCPServer
from .core import Recipe,doctor,scores
from . import jobs,automation
from .schemas import Config,Rain
server=MCPServer('NWP Workstation')

@server.tool()
def plan_wrf(config:Config)->dict:
    """Dry run a Lambert domain in metres. Estimates only, no model execution."""
    return Recipe(**config.model_dump()).plan()

@server.tool()
def domain_outline(config:Config)->dict:
    """Get approximate Lambert nest outlines as longitude/latitude GeoJSON in degrees."""
    from .domain import preview
    return preview(Recipe(**config.model_dump()))

@server.tool()
def verify_precipitation(samples:Rain)->dict:
    """Score paired interval totals in mm. Events are at or above threshold in mm."""
    return scores(**samples.model_dump())

@server.tool()
def get_system_capabilities()->dict:
    """Check local installation indicators and disk space in GiB."""
    return doctor()

@server.tool()
def job_status(job_id:str)->dict:
    """Read progress by 32 hexadecimal character job ID, without raw logs."""
    s=jobs.status(job_id)
    return {k:s[k] for k in ['id','stage','completed','status'] if k in s}

if automation.enabled():
    @server.tool()
    def run_approved_wrf(config:Config)->dict:
        """Spend one operator authorization on an exact WRF recipe. Returns queued job ID."""
        return automation.launch(Recipe(**config.model_dump()))

    @server.tool()
    def cancel_approved_wrf(job_id:str)->dict:
        """Request cancellation of the approved active WRF job by hexadecimal ID."""
        return automation.stop(job_id)


