from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.models import Building, DemoOperation, SimulatorState, Telemetry


class SimulatorRepository:
    def __init__(self, session: Session):
        self.session = session

    def state(self) -> SimulatorState | None:
        return self.session.get(SimulatorState, "main")

    def operation(self, operation_id: str) -> DemoOperation | None:
        return self.session.get(DemoOperation, operation_id)

    def latest_time(self) -> datetime | None:
        return self.session.scalar(
            select(func.max(Telemetry.timestamp)).where(Telemetry.quality == "good")
        )

    def buildings(self) -> list[Building]:
        return list(self.session.scalars(select(Building).order_by(Building.id)))

    def baseline_occupancy(self, object_id: str) -> float:
        value = self.session.scalar(
            select(Telemetry.value)
            .where(
                Telemetry.object_id == object_id,
                Telemetry.metric == "occupancy",
                Telemetry.quality == "good",
            )
            .order_by(Telemetry.timestamp, Telemetry.id)
            .limit(1)
        )
        if value is None:
            raise ValueError("missing initial occupancy sample")
        return value
