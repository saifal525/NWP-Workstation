from pydantic import BaseModel, ConfigDict, Field


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    start: str = Field(description="GFS UTC cycle YYYY-MM-DDTHHZ")
    lat: float = Field(gt=-90, lt=90, description="Latitude degrees north")
    lon: float = Field(ge=-180, le=180, description="Longitude degrees east")
    spacing: list[int] = Field(
        min_length=1, max_length=3, description="Outer to inner metres, ratio 3"
    )
    nx: int = Field(61, ge=51, le=401)
    ny: int = Field(61, ge=51, le=401)
    levels: int = Field(40, ge=35, le=80)
    hours: int = Field(6, ge=1, le=72)
    interval: int = Field(6, description="Boundary interval hours")
    output_minutes: int = 60
    ranks: int = 2
    feedback: int = 0
    projection: str = "auto"
    cu: int = 1
    microphysics: int = 6


class Rain(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    forecast: list[float] = Field(min_length=1, max_length=100000)
    observed: list[float] = Field(min_length=1, max_length=100000)
    threshold: float = Field(default=1, gt=0)
