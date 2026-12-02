from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Status = Literal["normal", "warning", "critical", "offline"]


class Envelope[T](BaseModel):
    data: T
    request_id: str


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorEnvelope(BaseModel):
    error: ErrorDetail
    request_id: str


class BuildingView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    campus_id: str
    name: str
    category: str
    description: str
    floors: int
    capacity: int
    x: float
    z: float
    width: float
    depth: float
    height: float
    occupancy: int
    status: Status
    updated_at: datetime


class Overview(BaseModel):
    campus_name: str
    building_count: int
    device_count: int
    occupancy: int
    open_alerts: int
    electricity_kwh: float
    water_m3: float
    source: Literal["simulator"] = "simulator"
    simulated_at: datetime


class TelemetryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["simulator"]
    object_id: str = Field(min_length=1, max_length=64)
    metric: Literal["occupancy", "temperature", "power"]
    value: float = Field(ge=0, allow_inf_nan=False)
    unit: Literal["person", "degC", "kW"]
    timestamp: AwareDatetime
    quality: Literal["good", "suspect", "bad"]

    @model_validator(mode="after")
    def metric_units(self) -> "TelemetryInput":
        units = {"occupancy": "person", "temperature": "degC", "power": "kW"}
        if self.unit != units[self.metric]:
            raise ValueError("metric and unit do not match")
        if self.metric == "occupancy" and not self.value.is_integer():
            raise ValueError("occupancy must be an integer")
        return self
