import json
from collections.abc import AsyncIterator
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import AwareDatetime
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.responses import StreamingResponse

from app.domain.contracts import (
    AlertActionInput,
    AlertView,
    BuildingView,
    CampusSnapshot,
    DemoResult,
    DeviceDetail,
    DeviceView,
    EnergyView,
    Envelope,
    GuidePlan,
    Overview,
    ScenarioInput,
    SimulatorActionInput,
    SimulatorView,
    TelemetryInput,
)
from app.infrastructure.database import SessionLocal, begin_snapshot, begin_write, get_session
from app.infrastructure.simulator_worker import notify_simulator
from app.repositories.campus import CampusRepository
from app.services.alerts import AlertService
from app.services.campus import CampusService
from app.services.devices import DeviceService
from app.services.emergencies import EmergencyService
from app.services.energy import EnergyService
from app.services.guide import GuideService
from app.services.navigation import NavigationService
from app.services.simulator import SimulatorService
from app.services.telemetry import ingest

router = APIRouter(prefix="/api/v1")
DB = Annotated[Session, Depends(get_session)]


def write_session(session: DB) -> Session:
    begin_write(session)
    return session


WriteDB = Annotated[Session, Depends(write_session)]


def service(session: Session) -> CampusService:
    return CampusService(CampusRepository(session))


@router.get("/live", response_model=Envelope[dict[str, str]])
def live(request: Request) -> dict[str, object]:
    # Render's probe must not wake an otherwise idle Neon compute.
    return {"data": {"status": "ok", "process": "alive"}, "request_id": request.state.request_id}


@router.get("/health", response_model=Envelope[dict[str, str]])
def health(request: Request, session: DB) -> dict[str, object]:
    session.execute(text("SELECT 1"))
    revision = session.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    service(session).overview()
    return {
        "data": {"status": "ok", "database": "ready", "revision": revision, "source": "simulator"},
        "request_id": request.state.request_id,
    }


@router.get("/buildings", response_model=Envelope[list[BuildingView]])
def buildings(request: Request, session: DB) -> dict[str, object]:
    return {"data": service(session).buildings(), "request_id": request.state.request_id}


@router.get("/buildings/{object_id}", response_model=Envelope[BuildingView])
def building(object_id: str, request: Request, session: DB) -> dict[str, object]:
    return {"data": service(session).building(object_id), "request_id": request.state.request_id}


@router.get("/overview", response_model=Envelope[Overview])
def overview(request: Request, session: DB) -> dict[str, object]:
    begin_snapshot(session)
    return {"data": service(session).overview(), "request_id": request.state.request_id}


@router.post("/telemetry", response_model=Envelope[dict[str, int | bool]])
def telemetry(sample: TelemetryInput, request: Request, session: WriteDB) -> dict[str, object]:
    try:
        sample_id, created = ingest(session, sample)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return {"data": {"id": sample_id, "created": created}, "request_id": request.state.request_id}


def snapshot_data(session: Session) -> CampusSnapshot:
    svc = service(session)
    return CampusSnapshot(
        buildings=svc.buildings(),
        overview=svc.overview(),
        alerts=AlertService(session).list(),
        devices=DeviceService(session).devices(),
        navigation=NavigationService(session).graph(),
        emergencies=EmergencyService(session).events(),
        simulation_runs=EmergencyService(session).runs(),
        simulator=SimulatorService(session).view(),
    )


def snapshot(request_id: str) -> str:
    with SessionLocal() as session:
        begin_snapshot(session)
        data = snapshot_data(session).model_dump(mode="json")
        return json.dumps({"data": data, "request_id": request_id}, ensure_ascii=False)


@router.get("/snapshot", response_model=Envelope[CampusSnapshot])
def current_snapshot(request: Request, session: DB) -> dict[str, object]:
    begin_snapshot(session)
    return {"data": snapshot_data(session), "request_id": request.state.request_id}


@router.get("/alerts", response_model=Envelope[list[AlertView]])
def alerts(
    request: Request,
    session: DB,
    status: Literal["active", "open", "acknowledged", "resolved"] | None = None,
    object_id: str | None = None,
) -> dict[str, object]:
    begin_snapshot(session)
    return {
        "data": AlertService(session).list(status, object_id),
        "request_id": request.state.request_id,
    }


@router.get("/alerts/{alert_id}", response_model=Envelope[AlertView])
def alert_detail(alert_id: str, request: Request, session: DB) -> dict[str, object]:
    begin_snapshot(session)
    return {"data": AlertService(session).get(alert_id), "request_id": request.state.request_id}


@router.post("/alerts/{alert_id}/actions", response_model=Envelope[AlertView])
def alert_action(
    alert_id: str, command: AlertActionInput, request: Request, session: WriteDB
) -> dict[str, object]:
    result = AlertService(session).act(alert_id, command, SimulatorService(session).state().clock)
    session.commit()
    return {"data": result, "request_id": request.state.request_id}


@router.get("/simulator", response_model=Envelope[SimulatorView])
def simulator(request: Request, session: DB) -> dict[str, object]:
    return {"data": SimulatorService(session).view(), "request_id": request.state.request_id}


@router.post("/simulator/actions", response_model=Envelope[DemoResult])
def simulator_action(
    command: SimulatorActionInput, request: Request, session: WriteDB
) -> dict[str, object]:
    result = SimulatorService(session).control(command)
    session.commit()
    notify_simulator()
    return {"data": result, "request_id": request.state.request_id}


@router.post("/demo/scenarios/{scenario}", response_model=Envelope[DemoResult])
def demo_scenario(
    scenario: str, command: ScenarioInput, request: Request, session: WriteDB
) -> dict[str, object]:
    result = SimulatorService(session).scenario(scenario, command)
    session.commit()
    return {"data": result, "request_id": request.state.request_id}


@router.get(
    "/events",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def events(request: Request) -> StreamingResponse:
    hub = request.app.state.snapshot_hub
    queue = await hub.subscribe()

    async def stream() -> AsyncIterator[str]:
        try:
            while not await request.is_disconnected():
                event, data = await queue.get()
                payload = json.dumps(
                    {"data": data, "request_id": request.state.request_id}, ensure_ascii=False
                )
                yield f"event: {event}\ndata: {payload}\n\n"
                if event == "unavailable":
                    return
        finally:
            await hub.unsubscribe(queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/energy", response_model=Envelope[EnergyView])
def energy(
    request: Request,
    session: DB,
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
    building_id: str | None = None,
) -> dict[str, object]:
    begin_snapshot(session)
    return {
        "data": EnergyService(session).query(start, end, building_id),
        "request_id": request.state.request_id,
    }


@router.get("/devices", response_model=Envelope[list[DeviceView]])
def devices(
    request: Request,
    session: DB,
    building_id: str | None = None,
    status: Literal["normal", "fault", "offline", "maintenance"] | None = None,
) -> dict[str, object]:
    begin_snapshot(session)
    return {
        "data": DeviceService(session).devices(building_id, status),
        "request_id": request.state.request_id,
    }


@router.get("/devices/{object_id}", response_model=Envelope[DeviceDetail])
def device(object_id: str, request: Request, session: DB) -> dict[str, object]:
    begin_snapshot(session)
    return {
        "data": DeviceService(session).detail(object_id),
        "request_id": request.state.request_id,
    }


@router.get("/guide", response_model=Envelope[GuidePlan])
def guide(request: Request, session: DB) -> dict[str, object]:
    begin_snapshot(session)
    return {"data": GuideService(session).plan(), "request_id": request.state.request_id}
