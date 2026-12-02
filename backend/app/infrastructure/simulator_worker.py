import asyncio
import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.domain.contracts import SimulatorActionInput
from app.domain.errors import DomainError
from app.infrastructure.database import SessionLocal
from app.services.simulator import SimulatorService

logger = logging.getLogger("campustwin.simulator")


def tick() -> None:
    with SessionLocal() as session:
        # Serialize all writers before any read; no lost updates or duplicate active alerts.
        session.execute(text("BEGIN IMMEDIATE"))
        service = SimulatorService(session)
        state = service.state()
        if not state.paused:
            service.control(
                SimulatorActionInput(
                    operation_id=(
                        f"auto-{state.step_index + 1}-{state.clock.strftime('%Y%m%d%H%M%S')}"
                    ),
                    action="step",
                )
            )
            session.commit()


async def run_simulator() -> None:
    while True:
        await asyncio.sleep(3)
        try:
            await asyncio.to_thread(tick)
        except (SQLAlchemyError, DomainError):
            logger.exception("simulator tick failed; next tick will retry")
