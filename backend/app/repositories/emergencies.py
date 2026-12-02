from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Alert, Building, DemoOperation, EmergencyEvent, SimulationRun


class EmergencyRepository:
    def __init__(self, session: Session):
        self.session = session

    def building(self, building_id: str) -> Building | None:
        return self.session.get(Building, building_id)

    def event(self, event_id: str) -> EmergencyEvent | None:
        return self.session.get(EmergencyEvent, event_id)

    def events(self, status: str | None = None) -> list[EmergencyEvent]:
        query = select(EmergencyEvent)
        if status:
            query = query.where(EmergencyEvent.status == status)
        return list(
            self.session.scalars(
                query.order_by(EmergencyEvent.created_at.desc(), EmergencyEvent.id)
            )
        )

    def active_event(self, building_id: str) -> EmergencyEvent | None:
        return self.session.scalar(
            select(EmergencyEvent).where(
                EmergencyEvent.building_id == building_id, EmergencyEvent.status == "active"
            )
        )

    def alert(self, event_id: str) -> Alert | None:
        return self.session.scalar(select(Alert).where(Alert.trigger_event_id == event_id))

    def run(self, run_id: str) -> SimulationRun | None:
        return self.session.get(SimulationRun, run_id)

    def runs(self, event_id: str | None = None) -> list[SimulationRun]:
        query = select(SimulationRun)
        if event_id:
            query = query.where(SimulationRun.event_id == event_id)
        return list(
            self.session.scalars(
                query.order_by(SimulationRun.created_at.desc(), SimulationRun.id).limit(20)
            )
        )

    def operation(self, operation_id: str) -> DemoOperation | None:
        return self.session.get(DemoOperation, operation_id)
