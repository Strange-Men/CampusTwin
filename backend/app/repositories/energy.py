from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.contracts import TelemetryInput
from app.domain.models import Building, EnergyReading


class EnergyRepository:
    def __init__(self, session: Session):
        self.session = session

    def buildings(self) -> list[Building]:
        return list(self.session.scalars(select(Building).order_by(Building.id)))

    def latest(self, building_id: str, kind: str) -> EnergyReading | None:
        return self.session.scalar(
            select(EnergyReading)
            .where(
                EnergyReading.building_id == building_id,
                EnergyReading.kind == kind,
                EnergyReading.quality == "good",
            )
            .order_by(EnergyReading.timestamp.desc())
            .limit(1)
        )

    def reference_values(self, building_id: str, kind: str, timestamp: datetime) -> list[float]:
        values = self.session.scalars(
            select(EnergyReading.baseline_value)
            .where(
                EnergyReading.building_id == building_id,
                EnergyReading.kind == kind,
                EnergyReading.quality == "good",
                EnergyReading.timestamp < timestamp,
                EnergyReading.baseline_value.is_not(None),
            )
            .order_by(EnergyReading.timestamp.desc())
            .limit(24)
        )
        return [value for value in values if value is not None]

    def add(
        self, sample: TelemetryInput, telemetry_id: int, baseline: float | None
    ) -> EnergyReading:
        reading = EnergyReading(
            building_id=sample.object_id,
            kind=sample.metric,
            value=sample.value,
            unit=sample.unit,
            timestamp=sample.timestamp,
            source=sample.source,
            baseline_value=baseline,
            quality=sample.quality,
            telemetry_id=telemetry_id,
        )
        self.session.add(reading)
        self.session.flush()
        return reading

    def window(self, start: datetime, end: datetime) -> list[EnergyReading]:
        return list(
            self.session.scalars(
                select(EnergyReading)
                .where(
                    EnergyReading.timestamp > start,
                    EnergyReading.timestamp <= end,
                    EnergyReading.quality == "good",
                )
                .order_by(EnergyReading.timestamp, EnergyReading.building_id, EnergyReading.kind)
            )
        )
