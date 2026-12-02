import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.responses import StreamingResponse

from app.domain.contracts import BuildingView, Envelope, Overview, TelemetryInput
from app.infrastructure.database import SessionLocal, get_session
from app.repositories.campus import CampusRepository
from app.services.campus import CampusService, DomainError
from app.services.telemetry import ingest

router = APIRouter(prefix="/api/v1")
DB = Annotated[Session, Depends(get_session)]


def service(session: Session) -> CampusService:
    return CampusService(CampusRepository(session))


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
    return {"data": service(session).overview(), "request_id": request.state.request_id}


@router.post("/telemetry", response_model=Envelope[dict[str, int | bool]])
def telemetry(sample: TelemetryInput, request: Request, session: DB) -> dict[str, object]:
    try:
        sample_id, created = ingest(session, sample)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return {"data": {"id": sample_id, "created": created}, "request_id": request.state.request_id}


def snapshot(request_id: str) -> str:
    with SessionLocal() as session:
        svc = service(session)
        data = {
            "buildings": [b.model_dump(mode="json") for b in svc.buildings()],
            "overview": svc.overview().model_dump(mode="json"),
        }
        return json.dumps({"data": data, "request_id": request_id}, ensure_ascii=False)


@router.get(
    "/events",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def events(request: Request) -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        while not await request.is_disconnected():
            try:
                payload = await asyncio.to_thread(snapshot, request.state.request_id)
                yield f"event: snapshot\ndata: {payload}\n\n"
            except DomainError:
                yield "event: unavailable\ndata: {}\n\n"
                return
            await asyncio.sleep(3)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
