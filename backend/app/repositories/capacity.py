from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.models import (
    Alert,
    AlertAction,
    DemoOperation,
    EmergencyEvent,
    SimulationRun,
    Telemetry,
)


def stored_count(session: Session, resource: str) -> int:
    tables = {
        "telemetry": Telemetry,
        "operations": DemoOperation,
        "alerts": Alert,
        "actions": AlertAction,
        "events": EmergencyEvent,
        "runs": SimulationRun,
    }
    return session.scalar(select(func.count()).select_from(tables[resource])) or 0
