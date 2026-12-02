from typing import Literal

from fastapi import APIRouter, Request
from sqlalchemy import text

from app.api.routes import DB, WriteDB
from app.domain.contracts import (
    DemoFireInput,
    EmergencyBundle,
    EmergencyCloseInput,
    EmergencyCreateInput,
    EmergencyRunInput,
    EmergencyView,
    Envelope,
    NavigationGraph,
    SimulationView,
)
from app.services.emergencies import EmergencyService
from app.services.navigation import NavigationService

router = APIRouter(prefix="/api/v1")


@router.get("/navigation", response_model=Envelope[NavigationGraph])
def navigation(request: Request, session: DB) -> dict[str, object]:
    session.execute(text("BEGIN"))
    return {"data": NavigationService(session).graph(), "request_id": request.state.request_id}


@router.get("/emergencies", response_model=Envelope[list[EmergencyView]])
def emergencies(
    request: Request, session: DB, status: Literal["active", "closed"] | None = None
) -> dict[str, object]:
    session.execute(text("BEGIN"))
    return {
        "data": EmergencyService(session).events(status),
        "request_id": request.state.request_id,
    }


@router.post("/emergencies", response_model=Envelope[EmergencyView])
def create_emergency(
    command: EmergencyCreateInput, request: Request, session: WriteDB
) -> dict[str, object]:
    result = EmergencyService(session).create(command)
    session.commit()
    return {"data": result, "request_id": request.state.request_id}


@router.get("/emergencies/{event_id}", response_model=Envelope[EmergencyView])
def emergency(event_id: str, request: Request, session: DB) -> dict[str, object]:
    session.execute(text("BEGIN"))
    service = EmergencyService(session)
    return {
        "data": service.event_view(service.get_event(event_id)),
        "request_id": request.state.request_id,
    }


@router.post("/emergencies/{event_id}/close", response_model=Envelope[EmergencyView])
def close_emergency(
    event_id: str, command: EmergencyCloseInput, request: Request, session: WriteDB
) -> dict[str, object]:
    result = EmergencyService(session).close(event_id, command)
    session.commit()
    return {"data": result, "request_id": request.state.request_id}


@router.get("/emergencies/{event_id}/runs", response_model=Envelope[list[SimulationView]])
def simulation_history(event_id: str, request: Request, session: DB) -> dict[str, object]:
    session.execute(text("BEGIN"))
    service = EmergencyService(session)
    service.get_event(event_id)
    return {"data": service.runs(event_id), "request_id": request.state.request_id}


@router.post("/emergencies/{event_id}/runs", response_model=Envelope[SimulationView])
def simulate(
    event_id: str, command: EmergencyRunInput, request: Request, session: WriteDB
) -> dict[str, object]:
    result = EmergencyService(session).simulate(event_id, command)
    session.commit()
    return {"data": result, "request_id": request.state.request_id}


@router.get("/simulation-runs/{run_id}", response_model=Envelope[SimulationView])
def simulation(run_id: str, request: Request, session: DB) -> dict[str, object]:
    session.execute(text("BEGIN"))
    return {
        "data": EmergencyService(session).get_run(run_id),
        "request_id": request.state.request_id,
    }


@router.post("/demo/scenarios/D05", response_model=Envelope[EmergencyBundle])
def demo_fire(command: DemoFireInput, request: Request, session: WriteDB) -> dict[str, object]:
    result = EmergencyService(session).demo(command)
    session.commit()
    return {"data": result, "request_id": request.state.request_id}
