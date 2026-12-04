from sqlalchemy.orm import Session

from app.domain.errors import DomainError
from app.domain.models import SimulatorState
from app.infrastructure.config import get_settings
from app.infrastructure.database import begin_write
from app.repositories.capacity import stored_count


class CapacityError(DomainError):
    def __init__(self) -> None:
        super().__init__("DEMO_CAPACITY_REACHED", "演示存储已达上限，模拟已暂停，请管理员重置", 409)


def require_room(
    session: Session, resource: str, count: int = 1, *, pause_reserve: bool = False
) -> None:
    settings = get_settings()
    limit = (
        settings.telemetry_limit
        if resource == "telemetry"
        else settings.operation_limit
        if resource == "operations"
        else settings.history_limit
    )
    if resource == "operations" and pause_reserve:
        limit += 1
    if stored_count(session, resource) + count > limit:
        raise CapacityError()


def pause_after_capacity(session: Session) -> None:
    """The rejected business transaction is rolled back before persisting only pause."""
    begin_write(session)
    state = session.get(SimulatorState, "main")
    if state is not None:
        state.paused = True
        state.lease_expires_at = None
    session.commit()
    from app.infrastructure.simulator_worker import notify_simulator

    notify_simulator()
