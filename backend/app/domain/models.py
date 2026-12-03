from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base, UTCDateTime


class Campus(Base):
    __tablename__ = "campuses"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(40), default="Asia/Shanghai")


class DigitalObject(Base):
    __tablename__ = "digital_objects"
    __table_args__ = (CheckConstraint("kind IN ('building','device')", name="ck_object_kind"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))


class Building(Base):
    __tablename__ = "buildings"
    __table_args__ = (
        CheckConstraint("capacity > 0 AND floors > 0", name="ck_building_capacity"),
        CheckConstraint("width > 0 AND depth > 0 AND height > 0", name="ck_building_dimensions"),
        CheckConstraint(
            "status IN ('normal','warning','critical','offline')", name="ck_building_status"
        ),
        CheckConstraint("occupancy >= 0", name="ck_building_occupancy"),
    )
    id: Mapped[str] = mapped_column(ForeignKey("digital_objects.id"), primary_key=True)
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40))
    description: Mapped[str] = mapped_column(String(500))
    floors: Mapped[int] = mapped_column(Integer)
    capacity: Mapped[int] = mapped_column(Integer)
    x: Mapped[float] = mapped_column(Float)
    z: Mapped[float] = mapped_column(Float)
    width: Mapped[float] = mapped_column(Float)
    depth: Mapped[float] = mapped_column(Float)
    height: Mapped[float] = mapped_column(Float)
    occupancy: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="normal")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())


class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (
        CheckConstraint(
            "status IN ('normal','fault','offline','maintenance')", name="ck_device_status"
        ),
    )
    id: Mapped[str] = mapped_column(ForeignKey("digital_objects.id"), primary_key=True)
    building_id: Mapped[str] = mapped_column(ForeignKey("buildings.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(16), default="normal")


class Telemetry(Base):
    __tablename__ = "telemetry"
    __table_args__ = (
        UniqueConstraint("source", "object_id", "metric", "timestamp", name="uq_telemetry_sample"),
        CheckConstraint("quality IN ('good','suspect','bad')", name="ck_telemetry_quality"),
        CheckConstraint("value >= 0", name="ck_telemetry_value"),
        Index("ix_telemetry_object_metric_time", "object_id", "metric", "timestamp"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    object_id: Mapped[str] = mapped_column(ForeignKey("digital_objects.id"))
    metric: Mapped[str] = mapped_column(String(40))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(20))
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime())
    quality: Mapped[str] = mapped_column(String(16))


class EnergyReading(Base):
    __tablename__ = "energy_readings"
    __table_args__ = (
        UniqueConstraint("building_id", "kind", "timestamp", name="uq_energy_interval"),
        CheckConstraint("kind IN ('electricity','water')", name="ck_energy_kind"),
        CheckConstraint("value >= 0", name="ck_energy_value"),
        CheckConstraint(
            "(kind='electricity' AND unit='kWh') OR (kind='water' AND unit='m3')",
            name="ck_energy_unit",
        ),
        Index("ix_energy_building_time", "building_id", "timestamp"),
        UniqueConstraint("telemetry_id", name="uq_energy_telemetry"),
        CheckConstraint("baseline_value >= 0", name="ck_energy_baseline"),
        CheckConstraint("quality IN ('good','suspect','bad')", name="ck_energy_quality"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[str] = mapped_column(ForeignKey("buildings.id"))
    kind: Mapped[str] = mapped_column(String(20))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(20))
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime())
    source: Mapped[str] = mapped_column(String(40))
    baseline_value: Mapped[float | None] = mapped_column(Float)
    quality: Mapped[str] = mapped_column(String(16))
    telemetry_id: Mapped[int] = mapped_column(ForeignKey("telemetry.id"))


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("severity IN ('warning','critical')", name="ck_alert_severity"),
        CheckConstraint("status IN ('open','acknowledged','resolved')", name="ck_alert_status"),
        Index("ix_alert_status_created", "status", "created_at"),
        Index(
            "uq_alert_active_rule",
            "object_id",
            "rule_code",
            unique=True,
            sqlite_where=text("status != 'resolved'"),
            postgresql_where=text("status != 'resolved'"),
        ),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    object_id: Mapped[str] = mapped_column(ForeignKey("digital_objects.id"), index=True)
    rule_code: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(String(500))
    suggestion: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    rule_version: Mapped[str] = mapped_column(String(32), default="v1")
    trigger_sample_id: Mapped[int | None] = mapped_column(ForeignKey("telemetry.id"))
    trigger_event_id: Mapped[str | None] = mapped_column(ForeignKey("emergency_events.id"))
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime())
    condition_active: Mapped[bool] = mapped_column(default=True)


class AlertAction(Base):
    __tablename__ = "alert_actions"
    __table_args__ = (
        CheckConstraint("action IN ('acknowledge','resolve','comment')", name="ck_action_kind"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[str] = mapped_column(ForeignKey("alerts.id"), index=True)
    action: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(String(500))
    actor: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class EmergencyEvent(Base):
    __tablename__ = "emergency_events"
    __table_args__ = (
        CheckConstraint("kind='fire'", name="ck_emergency_kind"),
        CheckConstraint("status IN ('active','closed')", name="ck_emergency_status"),
        CheckConstraint("risk_radius > 0", name="ck_emergency_radius"),
        Index(
            "uq_emergency_active_building",
            "building_id",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    building_id: Mapped[str] = mapped_column(ForeignKey("buildings.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    risk_radius: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())

    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class SimulationRun(Base):
    __tablename__ = "simulation_runs"
    __table_args__ = (
        CheckConstraint("status IN ('pending','completed','failed')", name="ck_run_status"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("emergency_events.id"), index=True)
    seed: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20))
    result: Mapped[dict[str, object]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class NavigationNode(Base):
    __tablename__ = "navigation_nodes"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    campus_id: Mapped[str] = mapped_column(ForeignKey("campuses.id"), index=True)
    building_id: Mapped[str | None] = mapped_column(ForeignKey("buildings.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    x: Mapped[float] = mapped_column(Float)
    z: Mapped[float] = mapped_column(Float)
    is_exit: Mapped[bool] = mapped_column(default=False)


class NavigationEdge(Base):
    __tablename__ = "navigation_edges"
    __table_args__ = (
        UniqueConstraint("from_node_id", "to_node_id", name="uq_navigation_edge"),
        CheckConstraint("distance > 0 AND from_node_id <> to_node_id", name="ck_edge_distance"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    from_node_id: Mapped[str] = mapped_column(ForeignKey("navigation_nodes.id"), index=True)
    to_node_id: Mapped[str] = mapped_column(ForeignKey("navigation_nodes.id"), index=True)
    distance: Mapped[float] = mapped_column(Float)
    accessible: Mapped[bool] = mapped_column(default=True)


class SimulatorState(Base):
    __tablename__ = "simulator_state"
    __table_args__ = (
        CheckConstraint("id = 'main' AND step_index >= 0", name="ck_simulator_singleton"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    seed: Mapped[int] = mapped_column(Integer)
    clock: Mapped[datetime] = mapped_column(UTCDateTime())
    paused: Mapped[bool] = mapped_column(default=True)
    step_index: Mapped[int] = mapped_column(Integer, default=0)
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class DemoOperation(Base):
    __tablename__ = "demo_operations"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    operation: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, object]] = mapped_column(JSON)
    result: Mapped[dict[str, object]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
