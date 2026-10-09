from datetime import date
from enum import Enum
from typing import Optional, Literal, List

from pydantic import BaseModel, Field


class AreaUnit(str, Enum):
    acre = "acre"
    hectare = "hectare"
    sqm = "sqm"


class Soil(str, Enum):
    sandy = "sandy"
    loam = "loam"
    clay = "clay"
    black = "black"


class Method(str, Enum):
    flood = "flood"
    sprinkler = "sprinkler"
    drip = "drip"


class FarmInput(BaseModel):
    crop: str
    sowing_date: date
    area: float = Field(gt=0, allow_inf_nan=False)
    area_unit: AreaUnit = AreaUnit.acre
    soil: Soil
    method: Method = Method.flood
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    last_irrigation_date: Optional[date] = None

    # Optional farmer-provided planning inputs
    soil_moisture_percent: Optional[float] = Field(
        default=None, ge=0, le=100, allow_inf_nan=False
    )
    rain_forecast_mm: Optional[float] = Field(
        default=None, ge=0, le=200, allow_inf_nan=False
    )
    rain_forecast_confidence_percent: float = Field(
        default=70, ge=0, le=100, allow_inf_nan=False
    )
    growth_stage: Optional[Literal[
        "Sowing / establishment",
        "Vegetative",
        "Flowering",
        "Grain / fruit development",
        "Maturity",
    ]] = None


class PumpInput(BaseModel):
    power_hp: float = Field(gt=0, allow_inf_nan=False)
    flow_lph: float = Field(gt=0, allow_inf_nan=False)
    feeder_id: str = Field(default="F1", min_length=1, max_length=80)

    efficiency_percent: Optional[float] = Field(
        default=None, ge=10, le=100, allow_inf_nan=False
    )
    energy_source: Optional[Literal[
        "Grid electricity", "Solar", "Diesel"
    ]] = None
    feeder_cap_kw: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    energy_rate_per_kwh: Optional[float] = Field(
        default=None, ge=0, allow_inf_nan=False
    )


class Window(BaseModel):
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=0, le=23)


class SupplyInput(BaseModel):
    windows: List[Window] = Field(
        default_factory=lambda: [Window(start_hour=0, end_hour=0)]
    )
    max_delay_hours: int = Field(default=48, ge=1, le=96)


class RecommendRequest(BaseModel):
    farm: FarmInput
    pump: PumpInput
    supply: SupplyInput = Field(default_factory=SupplyInput)
    language: Literal["en", "hi"] = "en"


class SimulateRequest(BaseModel):
    pumps: int = Field(default=20, ge=2, le=200)
    days: int = Field(default=30, ge=7, le=60)
    latitude: float = Field(default=23.0, ge=-90, le=90)
    longitude: float = Field(default=76.7, ge=-180, le=180)
    windows: List[Window] = Field(default_factory=lambda: [
        Window(start_hour=10, end_hour=16),
        Window(start_hour=18, end_hour=0),
    ])
    baseline_start_hour: int = Field(default=18, ge=0, le=23)
    feeder_cap_percent: int = Field(default=60, ge=10, le=100)
    seed: int = 42
    language: Literal["en", "hi"] = "en"