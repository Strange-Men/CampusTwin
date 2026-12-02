from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.contracts import TelemetryInput
from app.domain.models import Building, DigitalObject, Telemetry


class TelemetryRepository:
    def __init__(self, session: Session):
        self.session = session

    def object(self, object_id: str) -> DigitalObject | None:
        return self.session.get(DigitalObject, object_id)

    def building(self, object_id: str) -> Building | None:
        return self.session.get(Building, object_id)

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
