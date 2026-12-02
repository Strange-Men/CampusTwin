from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.contracts import TelemetryInput
from app.domain.models import Building, Device, DigitalObject, Telemetry


class TelemetryRepository:
    def __init__(self, session: Session):
        self.session = session

    def object(self, object_id: str) -> DigitalObject | None:
        return self.session.get(DigitalObject, object_id)

    def building(self, object_id: str) -> Building | None:
        return self.session.get(Building, object_id)

    def device(self, object_id: str) -> Device | None:
        return self.session.get(Device, object_id)

    def latest_good(self, object_id: str, metric: str) -> Telemetry | None:
        return self.session.scalar(
            select(Telemetry)
            .where(
                Telemetry.object_id == object_id,
                Telemetry.metric == metric,
                Telemetry.quality == "good",
            )
            .order_by(Telemetry.timestamp.desc(), Telemetry.id.desc())
            .limit(1)
        )

    def existing(self, sample: TelemetryInput) -> Telemetry | None:
        return self.session.scalar(
            select(Telemetry).where(
                Telemetry.source == sample.source,
                Telemetry.object_id == sample.object_id,
                Telemetry.metric == sample.metric,
                Telemetry.timestamp == sample.timestamp,
            )
        )

    def add(self, sample: TelemetryInput) -> Telemetry:
        reading = Telemetry(**sample.model_dump())
        self.session.add(reading)
        return reading

    def flush(self) -> None:
        self.session.flush()
