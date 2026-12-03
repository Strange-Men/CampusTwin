"""Administrator access, visitor read-only, rate, origin, capacity and stream guards."""

import asyncio
import json
from collections.abc import Iterator
from datetime import timedelta

import pytest
from app.domain.errors import DomainError
from app.domain.models import (
    Alert,
    AuthSession,
    DemoOperation,
    EmergencyEvent,
    SimulatorState,
    Telemetry,
)
from app.infrastructure.config import get_settings
from app.infrastructure.rate_limit import limiter
from app.infrastructure.simulator_worker import WorkerControl, run_simulator, tick
from app.main import app
from app.services.seed import BASE_TIME
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from test_baseline import sample

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
ADMIN_PASSWORD = "TEST_ONLY_CAMPUS_ADMIN_PASSWORD_12345"


def fresh(address: str, headers: dict[str, str] | None = None) -> TestClient:
    limiter.clear()
    return TestClient(
        app, raise_server_exceptions=False, headers=headers or {}, client=(address, 5000)
    )


def login(client: TestClient, password: str = ADMIN_PASSWORD) -> str:
    response = client.post(
        "/api/v1/auth/login", json={"username": "demo-admin", "password": password}
    )
    assert response.status_code == 200, response.text
    return str(response.json()["data"]["token"])


def admin(address: str) -> TestClient:
    client = fresh(address)
    token = login(client)
    client.headers.update({"Authorization": "Bearer " + token, "X-Campus-Confirm": "reset"})
    return client


def write_routes() -> Iterator[tuple[str, str]]:
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/v1"):
            continue
        if route.path == "/api/v1/auth/login":
            continue
        for method in sorted(route.methods & WRITE_METHODS):
            path = route.path
            for name, value in (
                ("alert_id", "alt-none"),
                ("event_id", "evt-none"),
                ("run_id", "run-none"),
                ("object_id", "bld-library"),
                ("scenario", "D02"),
            ):
                path = path.replace("{" + name + "}", value)
            yield method, path


def test_visitor_can_read_six_modules_but_every_write_needs_admin(
    client: TestClient, db: Session
) -> None:
    visitor = fresh("10.2.0.1")
    for path in (
        "/api/v1/snapshot",
        "/api/v1/buildings",
        "/api/v1/alerts",
        "/api/v1/energy",
        "/api/v1/devices",
        "/api/v1/emergencies",
        "/api/v1/guide",
        "/api/v1/overview",
    ):
        response = visitor.get(path)
        assert response.status_code == 200, (path, response.text)

    counts = {
        model: db.scalar(select(func.count()).select_from(model))
        for model in (Telemetry, Alert, DemoOperation, EmergencyEvent)
    }
    routes = list(write_routes())
    assert len(routes) >= 9
    for method, path in routes:
        response = visitor.request(method, path, json={})
        assert response.status_code == 401, (method, path, response.text)
        assert response.json()["error"]["code"] == "AUTH_REQUIRED"
        assert response.json()["request_id"] == response.headers["X-Request-ID"]
    db.expire_all()
    for model, count in counts.items():
        assert db.scalar(select(func.count()).select_from(model)) == count


def test_login_logout_verify_and_revoked_token_reuse(client: TestClient) -> None:
    visitor = fresh("10.3.0.1")
    assert visitor.get("/api/v1/auth/session").json()["data"] == {
        "role": "visitor",
        "expires_at": None,
    }
    client = fresh("10.3.0.2")
    token = login(client)
    client.headers["Authorization"] = "Bearer " + token
    current = client.get("/api/v1/auth/session").json()["data"]
    assert current["role"] == "admin" and current["expires_at"].endswith("Z")
    step = {"operation_id": "auth-step", "action": "step"}
    assert client.post("/api/v1/simulator/actions", json=step).status_code == 200
    assert client.post("/api/v1/auth/logout", json={}).status_code == 200
    assert client.get("/api/v1/auth/session").status_code == 401
    assert client.post("/api/v1/simulator/actions", json=step).status_code == 401


@pytest.mark.parametrize("token", ["short", "x" * 42, "y" * 44, "a" * 43])
def test_malformed_forged_and_unknown_tokens_are_rejected(client: TestClient, token: str) -> None:
    visitor = fresh("10.4.0.1")
    response = visitor.post(
        "/api/v1/simulator/actions",
        headers={"Authorization": "Bearer " + token},
        json={"operation_id": "forged", "action": "step"},
    )
    assert response.status_code == 401


def test_expired_and_rotated_sessions_are_revoked(client: TestClient, db: Session) -> None:
    client = admin("10.5.0.1")
    token = client.headers["Authorization"][7:]
    db.execute(update(AuthSession).values(expires_at=BASE_TIME - timedelta(minutes=1)))
    db.commit()
    expired = client.post(
        "/api/v1/simulator/actions", json={"operation_id": "expired", "action": "step"}
    )
    assert expired.status_code == 401 and expired.json()["error"]["code"] == "AUTH_EXPIRED"

    db.execute(update(AuthSession).values(fingerprint="0" * 64))
    db.commit()
    rotated = client.post(
        "/api/v1/simulator/actions",
        headers={"Authorization": "Bearer " + token},
        json={"operation_id": "rotated", "action": "step"},
    )
    assert rotated.status_code == 401 and rotated.json()["error"]["code"] == "AUTH_REQUIRED"


def test_origin_json_confirmation_and_anonymous_reset(client: TestClient) -> None:
    visitor = fresh("10.6.0.1")
    for origin in ("https://evil.example", "null", "http://localhost:5173.evil.example"):
        assert visitor.get("/api/v1/buildings", headers={"Origin": origin}).status_code == 403
    assert (
        visitor.get("/api/v1/buildings", headers={"Origin": "http://localhost:5173"}).status_code
        == 200
    )
    token = login(visitor)
    visitor.headers["Origin"] = "http://localhost:5173"
    visitor.headers["Authorization"] = "Bearer " + token
    plain = visitor.post(
        "/api/v1/simulator/actions",
        content=b"{}",
        headers={"Content-Type": "text/plain"},
    )
    assert plain.status_code == 415 and plain.json()["error"]["code"] == "JSON_REQUIRED"
    visitor.post(
        "/api/v1/simulator/actions", json={"operation_id": "before-reset", "action": "step"}
    )
    before = visitor.get("/api/v1/simulator").json()["data"]
    reset = {"operation_id": "reset-unconfirmed", "action": "reset"}
    unconfirmed = visitor.post("/api/v1/simulator/actions", json=reset)
    assert unconfirmed.status_code == 403
    assert unconfirmed.json()["error"]["code"] == "RESET_CONFIRM_REQUIRED"
    anonymous = fresh("10.6.0.2")
    denied = anonymous.post(
        "/api/v1/simulator/actions", headers={"X-Campus-Confirm": "reset"}, json=reset
    )
    assert denied.status_code == 401
    assert visitor.get("/api/v1/simulator").json()["data"] == before
    confirmed = visitor.post(
        "/api/v1/simulator/actions", headers={"X-Campus-Confirm": "reset"}, json=reset
    )
    assert confirmed.status_code == 200


def test_login_write_read_and_reset_rate_limits(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = get_settings()
    limiter.clear()
    monkeypatch.setattr(settings, "login_limit", 2)
    guesser = fresh("10.7.0.1")
    for _ in range(2):
        assert (
            guesser.post(
                "/api/v1/auth/login", json={"username": "demo-admin", "password": "wrong-pass"}
            ).status_code
            == 401
        )
    blocked = guesser.post(
        "/api/v1/auth/login", json={"username": "demo-admin", "password": "wrong-pass"}
    )
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "RATE_LIMITED"

    monkeypatch.setattr(settings, "write_limit", 2)
    writer = admin("10.7.0.2")
    for index in range(2):
        assert (
            writer.post(
                "/api/v1/simulator/actions",
                json={"operation_id": f"limited-{index}", "action": "step"},
            ).status_code
            == 200
        )
    assert (
        writer.post(
            "/api/v1/simulator/actions", json={"operation_id": "limited-2", "action": "step"}
        ).status_code
        == 429
    )

    monkeypatch.setattr(settings, "read_limit", 2)
    reader = fresh("10.7.0.3")
    assert [reader.get("/api/v1/buildings").status_code for _ in range(2)] == [200, 200]
    assert reader.get("/api/v1/buildings").status_code == 429
    assert reader.get("/api/v1/live").status_code == 200

    monkeypatch.setattr(settings, "reset_limit", 1)
    resets = admin("10.7.0.4")
    assert (
        resets.post(
            "/api/v1/simulator/actions", json={"operation_id": "reset-1", "action": "reset"}
        ).status_code
        == 200
    )
    assert (
        resets.post(
            "/api/v1/simulator/actions", json={"operation_id": "reset-2", "action": "reset"}
        ).status_code
        == 429
    )


def test_capacity_rejects_write_and_pauses_without_partial_rows(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "telemetry_limit", 307)
    first = client.post(
        "/api/v1/telemetry",
        json=sample(timestamp=(BASE_TIME + timedelta(days=30)).isoformat()),
    )
    assert first.status_code == 200
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Telemetry)) == 307

    rejected = client.post(
        "/api/v1/telemetry",
        json=sample(timestamp=(BASE_TIME + timedelta(days=31)).isoformat()),
    )
    assert rejected.status_code == 409
    assert rejected.json()["error"]["code"] == "DEMO_CAPACITY_REACHED"
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Telemetry)) == 307
    assert db.get(SimulatorState, "main").paused is True


def test_cloud_lease_expires_and_resume_records_deadline(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "deployment", "cloud")
    control = client.post(
        "/api/v1/simulator/actions", json={"operation_id": "resume", "action": "resume"}
    )
    assert control.status_code == 200
    db.expire_all()
    state = db.get(SimulatorState, "main")
    assert state.paused is False and state.lease_expires_at is not None

    state.lease_expires_at = BASE_TIME - timedelta(seconds=1)
    db.commit()
    assert tick() == (True, None)
    db.expire_all()
    assert db.get(SimulatorState, "main").paused is True


def test_paused_worker_waits_without_polling_database(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.infrastructure import simulator_worker

    state = db.get(SimulatorState, "main")
    assert state is not None
    state.paused = True
    db.commit()
    reads: list[str] = []
    ticks: list[str] = []

    def read_state() -> tuple[bool, None]:
        reads.append("read")
        return True, None

    def run_tick() -> tuple[bool, None]:
        ticks.append("tick")
        return True, None

    monkeypatch.setattr(simulator_worker, "current_state", read_state)
    monkeypatch.setattr(simulator_worker, "tick", run_tick)

    async def scenario() -> int:
        control = WorkerControl()
        task = asyncio.create_task(run_simulator(control))
        await asyncio.sleep(0.2)
        assert ticks == [] and len(reads) == 1
        control.changed.set()
        await asyncio.sleep(0.1)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        return len(reads)

    assert asyncio.run(scenario()) == 2


def test_snapshot_hub_shares_snapshots_and_heartbeats() -> None:
    from app.infrastructure.streams import SnapshotHub

    payload: dict[str, int] = {"value": 1}
    calls: list[str] = []

    def snapshot(request_id: str) -> str:
        calls.append(request_id)
        return json.dumps({"data": payload, "request_id": request_id})

    async def scenario() -> None:
        hub = SnapshotHub(snapshot, limit=2, interval=0.2)
        first = await hub.subscribe()
        await asyncio.sleep(0.05)
        assert len(calls) == 1
        assert first.get_nowait() == ("snapshot", {"value": 1})
        second = await hub.subscribe()
        assert second.get_nowait() == ("snapshot", {"value": 1})
        with pytest.raises(DomainError) as limited:
            await hub.subscribe()
        assert limited.value.code == "STREAM_LIMITED"
        await asyncio.sleep(0.25)
        assert len(calls) == 2
        assert first.get_nowait() == ("heartbeat", {})
        assert second.get_nowait() == ("heartbeat", {})
        await hub.unsubscribe(first)
        await hub.unsubscribe(second)
        assert hub.task is None

    asyncio.run(scenario())


def test_snapshot_hub_reports_unavailable_when_database_fails() -> None:
    from app.infrastructure.streams import SnapshotHub

    def broken(request_id: str) -> str:
        raise DomainError("DATABASE_UNAVAILABLE", "数据库未就绪", 503)

    async def scenario() -> None:
        hub = SnapshotHub(broken, limit=2, interval=0.01)
        queue = await hub.subscribe()
        event, data = await asyncio.wait_for(queue.get(), timeout=1)
        assert event == "unavailable" and data == {}

    asyncio.run(scenario())
