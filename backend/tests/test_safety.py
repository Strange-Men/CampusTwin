from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from alembic import command
from alembic.config import Config
from app.domain.models import Alert, AlertAction, Building, DemoOperation, SimulatorState, Telemetry
from app.services.alerts import crowd_severity
from app.services.seed import BASE_TIME
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_baseline import sample


def scenario(client: TestClient, key: str = "trigger", mode: str = "trigger") -> dict:
    response = client.post("/api/v1/demo/scenarios/D02", json={"operation_id": key, "mode": mode})
    assert response.status_code == 200, response.text
    return response.json()["data"]


@pytest.mark.parametrize(
    "value, expected", [(799, None), (800, "warning"), (999, "warning"), (1000, "critical")]
)
def test_crowd_rule_boundaries(value: int, expected: str | None) -> None:
    assert crowd_severity(value, 1000) == expected


def test_d02_complete_lifecycle_with_persisted_evidence(client: TestClient, db: Session) -> None:
    first = scenario(client)
    assert first["simulator"]["clock"] == "2026-12-02T00:01:00Z"
    assert scenario(client) == first
    assert (
        client.post(
            "/api/v1/demo/scenarios/D02", json={"operation_id": "trigger", "mode": "recover"}
        ).status_code
        == 409
    )
    alert_id = first["alert_ids"][0]
    alert = client.get(f"/api/v1/alerts/{alert_id}").json()["data"]
    assert alert["rule_version"] == "v1"
    assert alert["severity"] == "critical" and alert["condition_active"]
    assert alert["trigger_sample_id"] == first["sample_ids"][0]
    assert client.get("/api/v1/snapshot").json()["data"]["buildings"][3]["id"]
    building = client.get("/api/v1/buildings/bld-library").json()["data"]
    assert building["occupancy"] == 960 and building["status"] == "critical"

    def act(action: str):
        return client.post(
            f"/api/v1/alerts/{alert_id}/actions", json={"action": action, "note": "演示处置"}
        )

    assert act("resolve").status_code == 409
    assert act("acknowledge").status_code == 200
    assert act("acknowledge").status_code == 409
    assert act("resolve").status_code == 409
    scenario(client, "recover", "recover")
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["status"] == "normal"
    assert client.get("/api/v1/overview").json()["data"]["open_alerts"] == 1
    resolved = act("resolve")
    assert resolved.status_code == 200
    assert [a["action"] for a in resolved.json()["data"]["actions"]] == ["acknowledge", "resolve"]
    assert client.get("/api/v1/alerts?status=active").json()["data"] == []
    assert (
        len(client.get("/api/v1/alerts?status=resolved&object_id=bld-library").json()["data"]) == 1
    )
    assert client.get("/api/v1/overview").json()["data"]["open_alerts"] == 0
    db.expire_all()
    assert db.get(Alert, alert_id).status == "resolved"
    assert db.scalar(select(func.count()).select_from(AlertAction)) == 2
    assert db.get(Telemetry, first["sample_ids"][0]).value == 960
    assert act("comment").status_code == 409


def test_warning_upgrades_without_duplicate_and_stale_bad_do_not_clear(
    client: TestClient, db: Session
) -> None:
    for minute, value in [(1, 640), (2, 800), (3, 960)]:
        assert (
            client.post(
                "/api/v1/telemetry",
                json=sample(
                    value=value, timestamp=(BASE_TIME + timedelta(minutes=minute)).isoformat()
                ),
            ).status_code
            == 200
        )
    alerts = client.get("/api/v1/alerts?status=active").json()["data"]
    assert len(alerts) == 1 and alerts[0]["severity"] == "critical"
    assert len(alerts[0]["actions"]) == 1
    for changes in [
        dict(value=1, quality="bad", timestamp="2026-12-02T00:10:00Z"),
        dict(value=1, quality="suspect", timestamp="2026-12-02T00:11:00Z"),
        dict(value=1, timestamp="2026-12-02T00:00:30Z"),
    ]:
        assert client.post("/api/v1/telemetry", json=sample(**changes)).status_code == 200
    assert client.get("/api/v1/alerts?status=active").json()["data"] == alerts
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["occupancy"] == 960
    # The database independently rejects a second active object/rule alert.
    db.expire_all()
    original = db.get(Alert, alerts[0]["id"])
    duplicate = Alert(
        **{c.name: getattr(original, c.name) for c in Alert.__table__.columns if c.name != "id"},
        id="duplicate",
    )
    db.add(duplicate)
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_concurrent_same_and_distinct_samples_are_serialized(
    client: TestClient, db: Session
) -> None:
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(lambda _: client.post("/api/v1/telemetry", json=sample(value=960)), range(4))
        )
    assert [r.status_code for r in results] == [200] * 4
    assert sum(r.json()["data"]["created"] for r in results) == 1
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda i: client.post(
                    "/api/v1/telemetry",
                    json=sample(
                        value=961 + i, timestamp=(BASE_TIME + timedelta(minutes=2 + i)).isoformat()
                    ),
                ),
                range(4),
            )
        )
    assert all(r.status_code == 200 for r in results)
    assert len(client.get("/api/v1/alerts?status=active").json()["data"]) == 1
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["occupancy"] == 964


def test_ingestion_failure_rolls_back_sample_state_and_alert(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.main import app
    from app.services import telemetry

    original = telemetry.refresh_building_status

    def fail(session: Session, building: Building) -> None:
        original(session, building)
        raise RuntimeError("injected failure after rule evaluation")

    monkeypatch.setattr(telemetry, "refresh_building_status", fail)
    response = TestClient(app, raise_server_exceptions=False).post(
        "/api/v1/telemetry", json=sample(value=960)
    )
    assert response.status_code == 500
    db.expire_all()
    assert db.get(Building, "bld-library").status == "normal"
    assert db.scalar(select(func.count()).select_from(Telemetry)) == 306
    assert db.scalar(select(func.count()).select_from(Alert)) == 0


def test_simulator_pause_step_reset_replays_and_persists(client: TestClient, db: Session) -> None:
    def control(action: str, key: str):
        response = client.post(
            "/api/v1/simulator/actions", json={"operation_id": key, "action": action}
        )
        assert response.status_code == 200, response.text
        return response.json()["data"]

    assert client.get("/api/v1/simulator").json()["data"]["paused"]
    first = control("step", "step-1")
    occupancies = [
        (b["id"], b["occupancy"]) for b in client.get("/api/v1/buildings").json()["data"]
    ]
    assert control("step", "step-1") == first
    assert first["simulator"]["step_index"] == 1 and len(first["sample_ids"]) == 18
    assert not control("resume", "resume")["simulator"]["paused"]
    assert control("pause", "pause")["simulator"]["paused"]
    scenario(client)
    assert control("reset", "reset")["simulator"]["step_index"] == 0
    assert client.get("/api/v1/alerts").json()["data"] == []
    second = control("step", "step-2")
    assert second["simulator"] == first["simulator"]
    assert [
        (b["id"], b["occupancy"]) for b in client.get("/api/v1/buildings").json()["data"]
    ] == occupancies
    db.expire_all()
    assert db.get(SimulatorState, "main").step_index == 1
    assert db.scalar(select(func.count()).select_from(DemoOperation)) == 2


def test_rule_migration_preserves_populated_alert_actions(client: TestClient, db: Session) -> None:
    result = scenario(client)
    alert_id = result["alert_ids"][0]
    assert (
        client.post(
            f"/api/v1/alerts/{alert_id}/actions", json={"action": "acknowledge", "note": "已确认"}
        ).status_code
        == 200
    )
    db.close()
    config = Config("alembic.ini")
    command.downgrade(config, "0001")
    assert db.scalar(text("SELECT count(*) FROM alert_actions")) == 1
    db.close()
    command.upgrade(config, "head")
    command.check(config)
    assert db.scalar(select(func.count()).select_from(AlertAction)) == 1


def test_current_risk_can_fall_while_alert_retains_peak_and_first_evidence(
    client: TestClient,
) -> None:
    first = scenario(client)
    initial_id = first["sample_ids"][0]
    response = client.post(
        "/api/v1/telemetry", json=sample(value=700, timestamp="2026-12-02T00:02:00Z")
    )
    assert response.status_code == 200
    alert = client.get("/api/v1/alerts?status=active").json()["data"][0]
    assert alert["severity"] == "critical" and alert["trigger_sample_id"] == initial_id
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["status"] == "warning"
    assert (
        client.post(
            "/api/v1/telemetry",
            json=sample(value=1, quality="bad", timestamp="2028-01-01T00:00:00Z"),
        ).status_code
        == 200
    )
    result = client.post(
        "/api/v1/simulator/actions", json={"operation_id": "step-after-bad", "action": "step"}
    )
    assert result.json()["data"]["simulator"]["clock"] == "2026-12-02T00:03:00Z"


def test_concurrent_scenario_retry_reuses_one_operation_and_sample(client: TestClient) -> None:
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: client.post(
                    "/api/v1/demo/scenarios/D02",
                    json={"operation_id": "same-scenario", "mode": "trigger"},
                ),
                range(4),
            )
        )
    assert all(r.status_code == 200 for r in results)
    assert all(r.json()["data"] == results[0].json()["data"] for r in results)
    snapshot = client.get("/api/v1/snapshot").json()["data"]
    assert snapshot["simulator"]["clock"] == "2026-12-02T00:01:00Z"
    assert len(snapshot["alerts"]) == 1
