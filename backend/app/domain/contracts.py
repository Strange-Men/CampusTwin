from datetime import UTC, datetime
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
    electricity_kwh: float | None
    water_m3: float | None
    source: Literal["simulator"] = "simulator"
    simulated_at: datetime
    energy_start: datetime
    energy_end: datetime
    sample_revision: int


class TelemetryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["simulator"]
    object_id: str = Field(min_length=1, max_length=64)
    metric: Literal["occupancy", "temperature", "power", "electricity", "water"]
    value: float = Field(ge=0, allow_inf_nan=False)
    unit: Literal["person", "degC", "kW", "kWh", "m3"]
    timestamp: AwareDatetime
    quality: Literal["good", "suspect", "bad"]

    @model_validator(mode="after")
    def metric_units(self) -> "TelemetryInput":
        units = {
            "occupancy": "person",
            "temperature": "degC",
            "power": "kW",
            "electricity": "kWh",
            "water": "m3",
        }
        if self.unit != units[self.metric]:
            raise ValueError("metric and unit do not match")
        if self.metric == "occupancy" and not self.value.is_integer():
            raise ValueError("occupancy must be an integer")
        if self.metric in ("electricity", "water"):
            utc = self.timestamp.astimezone(UTC)
            if utc.minute or utc.second or utc.microsecond:
                raise ValueError("hourly energy timestamp must be a UTC hour boundary")
        return self


class AlertActionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action: Literal["acknowledge", "resolve", "comment"]
    note: str = Field(min_length=1, max_length=500)
    actor: Literal["demo-operator"] = "demo-operator"


class AlertActionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    action: str
    note: str
    actor: str
    created_at: datetime


class AlertView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    object_id: str
    object_name: str
    building_id: str
    rule_code: str
    rule_version: str
    severity: Literal["warning", "critical"]
    status: Literal["open", "acknowledged", "resolved"]
    message: str
    suggestion: str
    condition_active: bool
    trigger_sample_id: int | None
    created_at: datetime
    last_seen_at: datetime
    resolved_at: datetime | None
    actions: list[AlertActionView]


class SimulatorView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    seed: int
    clock: datetime
    paused: bool
    step_index: int
    source: Literal["simulator"] = "simulator"


class SimulatorActionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    action: Literal["step", "pause", "resume", "reset"]


class ScenarioInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    mode: Literal["trigger", "recover"] = "trigger"


class DemoResult(BaseModel):
    operation_id: str
    operation: str
    simulator: SimulatorView
    sample_ids: list[int]
    alert_ids: list[str]


class TelemetryView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    object_id: str
    source: str
    metric: str
    value: float
    unit: str
    timestamp: datetime
    quality: Literal["good", "suspect", "bad"]


class DeviceView(BaseModel):
    id: str
    building_id: str
    building_name: str
    name: str
    kind: str
    status: Literal["normal", "fault", "offline", "maintenance"]
    metric: str
    value: float | None
    unit: str
    timestamp: datetime | None
    quality: Literal["good"] | None
    source: str
    suggestion: str
    rule_version: str = "v1"
    threshold: float


class DeviceDetail(BaseModel):
    device: DeviceView
    samples: list[TelemetryView]


class EnergyPoint(BaseModel):
    timestamp: datetime
    electricity_kwh: float | None
    water_m3: float | None
    electricity_baseline_kwh: float | None
    water_baseline_m3: float | None
    electricity_samples: int
    water_samples: int
    expected_buildings: int


class EnergyComparison(BaseModel):
    building_id: str
    building_name: str
    electricity_kwh: float | None
    water_m3: float | None
    electricity_samples: int
    water_samples: int
    expected_intervals: int


class EnergyAnomaly(BaseModel):
    id: int
    building_id: str
    building_name: str
    kind: Literal["electricity", "water"]
    value: float
    baseline_value: float
    ratio: float | None
    unit: str
    timestamp: datetime
    telemetry_id: int
    suggestion: str


class EnergyView(BaseModel):
    source: Literal["simulator"] = "simulator"
    interval: Literal["hour"] = "hour"
    start: datetime
    end: datetime
    building_id: str | None
    electricity_kwh: float | None
    water_m3: float | None
    electricity_samples: int
    water_samples: int
    expected_samples: int
    points: list[EnergyPoint]
    comparison: list[EnergyComparison]
    anomalies: list[EnergyAnomaly]
    suggestions: list[str]
    baseline_method: str


class CampusSnapshot(BaseModel):
    buildings: list[BuildingView]
    overview: Overview
    alerts: list[AlertView]
    simulator: SimulatorView
    devices: list[DeviceView]
