from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Building, Device, Telemetry


class DeviceRepository:
    def __init__(self, session: Session):
        self.session = session

    def devices(self, building_id: str | None = None, status: str | None = None) -> list[Device]:
        query = select(Device)
        if building_id:
            query = query.where(Device.building_id == building_id)
        if status:
            query = query.where(Device.status == status)
        return list(self.session.scalars(query.order_by(Device.id)))

    def device(self, object_id: str) -> Device | None:
        return self.session.get(Device, object_id)

    def building(self, building_id: str) -> Building | None:
        return self.session.get(Building, building_id)

    def latest(self, object_id: str, metric: str) -> Telemetry | None:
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

    def history(self, object_id: str, limit: int = 48) -> list[Telemetry]:
        return list(
            self.session.scalars(
                select(Telemetry)
                .where(
                    Telemetry.object_id == object_id,
                )
                .order_by(Telemetry.timestamp.desc(), Telemetry.id.desc())
                .limit(limit)
            )
        )
