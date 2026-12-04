import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy.exc import SQLAlchemyError

from app.domain.contracts import SimulatorActionInput
from app.domain.errors import DomainError
from app.infrastructure.config import get_settings
from app.infrastructure.database import SessionLocal, begin_write
from app.services.capacity import CapacityError, pause_after_capacity
from app.services.simulator import SimulatorService

logger = logging.getLogger("campustwin.simulator")


class WorkerControl:
    def __init__(self) -> None:
        self.loop = asyncio.get_running_loop()
        self.changed = asyncio.Event()


controls: set[WorkerControl] = set()


def notify_simulator() -> None:
    for control in tuple(controls):
        if not control.loop.is_closed():
            control.loop.call_soon_threadsafe(control.changed.set)


def current_state() -> tuple[bool, datetime | None]:
    with SessionLocal() as session:
        state = SimulatorService(session).state()
        return state.paused, state.lease_expires_at


def tick() -> tuple[bool, datetime | None]:
    with SessionLocal() as session:
        begin_write(session)
        service = SimulatorService(session)
        state = service.state()
        if get_settings().cloud and (
            state.lease_expires_at is None or state.lease_expires_at <= datetime.now(UTC)
        ):
            state.paused = True
            state.lease_expires_at = None
            session.commit()
        elif not state.paused:
            try:
                stamp = state.clock.strftime("%Y%m%d%H%M%S")
                service.control(
                    SimulatorActionInput(
                        operation_id=f"auto-{state.step_index + 1}-{stamp}",
                        action="step",
                    )
                )
                session.commit()
            except CapacityError:
                session.rollback()
                pause_after_capacity(session)
                state = service.state()
        return state.paused, state.lease_expires_at


async def run_simulator(control: WorkerControl) -> None:
    controls.add(control)
    try:
        paused, lease = await asyncio.to_thread(current_state)
        while True:
            if paused:
                await control.changed.wait()
                control.changed.clear()
                paused, lease = await asyncio.to_thread(current_state)
                continue
            timeout = 3.0
            if get_settings().cloud:
                timeout = min(
                    timeout, max(0, (lease - datetime.now(UTC)).total_seconds()) if lease else 0
                )
            try:
                await asyncio.wait_for(control.changed.wait(), timeout=timeout)
                control.changed.clear()
                paused, lease = await asyncio.to_thread(current_state)
            except TimeoutError:
                try:
                    paused, lease = await asyncio.to_thread(tick)
                except (SQLAlchemyError, DomainError):
                    logger.exception("simulator_tick_failed")
                    paused = True
    except (SQLAlchemyError, DomainError):
        logger.exception("simulator_start_unavailable")
    finally:
        controls.discard(control)
