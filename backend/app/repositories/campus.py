from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.models import (
    Alert,
    Building,
    Campus,
    Device,
    EnergyReading,
    SimulatorState,
    Telemetry,
)


class CampusRepository:
    def __init__(self, session: Session):
        self.session = session

    def buildings(self) -> list[Building]:
        return list(self.session.scalars(select(Building).order_by(Building.id)))

    def building(self, object_id: str) -> Building | None:
        return self.session.get(Building, object_id)

    def campus(self) -> Campus | None:
        return self.session.scalar(select(Campus).order_by(Campus.id))

    def device_count(self) -> int:
        return self.session.scalar(select(func.count()).select_from(Device)) or 0

    def open_alerts(self) -> int:
        return (
            self.session.scalar(
                select(func.count()).select_from(Alert).where(Alert.status != "resolved")
            )
            or 0
        )

    def energy_sum(self, kind: str, start: datetime, end: datetime) -> float | None:
        value = self.session.scalar(
            select(func.sum(EnergyReading.value)).where(
                EnergyReading.kind == kind,
                EnergyReading.quality == "good",
                EnergyReading.timestamp > start,
                EnergyReading.timestamp <= end,
            )
        )
        return round(float(value), 2) if value is not None else None

    def simulator(self) -> SimulatorState | None:
        return self.session.get(SimulatorState, "main")

    def sample_revision(self) -> int:
        return self.session.scalar(select(func.max(Telemetry.id))) or 0
