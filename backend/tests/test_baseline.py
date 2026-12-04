from datetime import timedelta

import pytest
from alembic import command
from alembic.config import Config
from app.domain.models import Building, EnergyReading, Telemetry
from app.main import app
from app.repositories.campus import CampusRepository
from app.services.seed import BASE_TIME, seed
from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def sample(**changes: object) -> dict[str, object]:
    return {
        "source": "simulator",
        "object_id": "bld-library",
        "metric": "occupancy",
        "value": 333,
        "unit": "person",
        "timestamp": (BASE_TIME + timedelta(minutes=1)).isoformat(),
        "quality": "good",
        **changes,
    }


def test_health_building_and_overview_are_backed_by_seed(client: TestClient, db: Session) -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["data"]["revision"] == "0005"
    buildings = client.get("/api/v1/buildings").json()["data"]
    assert len(buildings) == db.scalar(select(func.count()).select_from(Building)) == 6
    assert {b["id"]: b["name"] for b in buildings} == {
        "bld-library": "图书馆",
        "bld-teaching": "第一教学楼",
        "bld-lab": "学科实验楼",
        "bld-sports": "体育馆",
        "bld-canteen": "第一食堂",
        "bld-dorm": "学生宿舍一区",
    }
    library = client.get("/api/v1/buildings/bld-library")
    assert library.json()["data"]["name"] == "图书馆"
    assert library.json()["data"]["occupancy"] == db.get(Building, "bld-library").occupancy
    assert library.headers["X-Request-ID"] == library.json()["request_id"]
    overview = client.get("/api/v1/overview").json()["data"]
    assert overview["occupancy"] == sum(b["occupancy"] for b in buildings)
    assert overview["electricity_kwh"] == round(
        db.scalar(select(func.sum(EnergyReading.value)).where(EnergyReading.kind == "electricity")),
        2,
    )


def test_missing_building_and_route_use_same_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/buildings/absent")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "BUILDING_NOT_FOUND"
    assert client.get("/absent").json()["error"]["code"] == "HTTP_ERROR"


@pytest.mark.parametrize(
    "changes",
    [
        {"unit": "kW"},
        {"value": -1},
        {"value": 1.5},
        {"timestamp": "2026-12-02T10:00:00"},
        {"source": "real-iot"},
        {"quality": "unknown"},
    ],
)
def test_adapter_rejects_invalid_contract(client: TestClient, changes: dict[str, object]) -> None:
    response = client.post("/api/v1/telemetry", json=sample(**changes))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_ingest_persists_maps_and_retries_idempotently(client: TestClient, db: Session) -> None:
    first = client.post("/api/v1/telemetry", json=sample())
    assert first.status_code == 200
    assert first.json()["data"]["created"] is True
    assert client.post("/api/v1/telemetry", json=sample()).json()["data"]["created"] is False
    conflict = client.post("/api/v1/telemetry", json=sample(value=334))
    assert conflict.status_code == 409
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["occupancy"] == 333
    db.expire_all()
    assert db.get(Building, "bld-library").occupancy == 333
    assert db.get(Telemetry, first.json()["data"]["id"]).value == 333


@pytest.mark.parametrize(
    "changes",
    [
        {"quality": "bad"},
        {"quality": "suspect"},
        {"timestamp": (BASE_TIME - timedelta(hours=1)).isoformat()},
    ],
)
def test_invalid_quality_or_stale_sample_cannot_overwrite_current_state(
    client: TestClient, changes: dict[str, object]
) -> None:
    before = client.get("/api/v1/buildings/bld-library").json()["data"]
    assert client.post("/api/v1/telemetry", json=sample(**changes)).status_code == 200
    assert client.get("/api/v1/buildings/bld-library").json()["data"] == before


def test_unknown_object_and_metric_object_mismatch(client: TestClient) -> None:
    assert client.post("/api/v1/telemetry", json=sample(object_id="unknown")).status_code == 404
    assert (
        client.post("/api/v1/telemetry", json=sample(object_id="dev-library-power")).status_code
        == 422
    )


def test_seed_is_idempotent_and_reset_is_repeatable(db: Session) -> None:
    baseline = [(b.id, b.occupancy) for b in db.scalars(select(Building).order_by(Building.id))]
    energy = list(db.scalars(select(EnergyReading.value).order_by(EnergyReading.id)))
    assert seed(db) is False
    assert seed(db, reset=True) is True
    db.commit()
    assert [
        (b.id, b.occupancy) for b in db.scalars(select(Building).order_by(Building.id))
    ] == baseline
    assert list(db.scalars(select(EnergyReading.value).order_by(EnergyReading.id))) == energy
    assert db.scalar(select(func.count()).select_from(Telemetry)) == 306


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE buildings SET capacity=0 WHERE id='bld-library'",
        "UPDATE buildings SET status='unknown' WHERE id='bld-library'",
        "UPDATE devices SET building_id='missing' WHERE id='dev-library-power'",
        "UPDATE energy_readings SET unit='W' WHERE id=1",
        "UPDATE telemetry SET object_id='missing' WHERE id=1",
    ],
)
def test_database_enforces_constraints(db: Session, statement: str) -> None:
    with pytest.raises(IntegrityError):
        db.execute(text(statement))
    db.rollback()


def test_migration_matches_models_and_roundtrips(db: Session) -> None:
    config = Config("alembic.ini")
    command.check(config)
    assert len(inspect(db.get_bind()).get_table_names()) == 16  # 14 domain + auth session + Alembic
    db.close()
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    command.check(config)


def test_openapi_is_available(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    assert schema["info"]["version"] == "0.8.0"
    assert "/api/v1/buildings/{object_id}" in schema["paths"]
    validation_schema = schema["paths"]["/api/v1/telemetry"]["post"]["responses"]["422"]
    assert validation_schema["content"]["application/json"]["schema"]["$ref"].endswith(
        "ErrorEnvelope"
    )


def test_unexpected_error_hides_details_and_retains_request_id(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(self: CampusRepository) -> list[Building]:
        raise RuntimeError("private internal details")

    monkeypatch.setattr(CampusRepository, "buildings", broken)
    response = TestClient(app, raise_server_exceptions=False).get("/api/v1/buildings")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "private internal details" not in response.text
    assert response.headers["X-Request-ID"] == response.json()["request_id"]
