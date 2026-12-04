from datetime import timedelta

import pytest
from alembic import command
from alembic.config import Config
from app.domain.models import Alert, Device, EnergyReading, Telemetry
from app.services.energy import is_energy_anomaly
from app.services.seed import BASE_TIME
from db_checks import foreign_key_violations
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session


def metric_sample(
    metric: str, value: float, minute: int = 60, **changes: object
) -> dict[str, object]:
    device = metric in ("temperature", "power")
    return dict(
        source="simulator",
        object_id="dev-library-" + metric if device else "bld-library",
        metric=metric,
        value=value,
        unit={"temperature": "degC", "power": "kW", "electricity": "kWh", "water": "m3"}[metric],
        timestamp=(BASE_TIME + timedelta(minutes=minute)).isoformat(),
        quality="good",
        **changes,
    )


def trigger(client: TestClient, scenario: str, mode: str = "trigger") -> dict:
    response = client.post(
        "/api/v1/demo/scenarios/" + scenario,
        json={"operation_id": scenario + "-" + mode, "mode": mode},
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


@pytest.mark.parametrize(
    "value,baseline,expected",
    [(150, 100, False), (150.001, 100, True), (0, 0, False), (1, 0, True)],
)
def test_energy_threshold_is_strict_and_zero_baseline_is_explicit(
    value: float, baseline: float, expected: bool
) -> None:
    assert is_energy_anomaly(value, baseline) is expected


def test_energy_window_totals_coverage_timezone_and_db_evidence(
    client: TestClient, db: Session
) -> None:
    result = client.get("/api/v1/energy").json()["data"]
    assert result["start"] == "2026-12-01T00:00:00Z" and result["end"] == "2026-12-02T00:00:00Z"
    assert len(result["points"]) == 24 and len(result["comparison"]) == 6
    assert (
        result["electricity_samples"]
        == result["water_samples"]
        == result["expected_samples"]
        == 144
    )
    assert result["anomalies"] == []
    assert result["electricity_kwh"] == round(
        db.scalar(select(func.sum(EnergyReading.value)).where(EnergyReading.kind == "electricity")),
        2,
    )
    assert sum(point["electricity_samples"] for point in result["points"]) == 144
    scoped = client.get(
        "/api/v1/energy",
        params={
            "building_id": "bld-library",
            "start": "2026-12-01T08:00:00+08:00",
            "end": "2026-12-02T08:00:00+08:00",
        },
    ).json()["data"]
    assert scoped["expected_samples"] == scoped["electricity_samples"] == 24
    assert scoped["electricity_kwh"] == next(
        row["electricity_kwh"]
        for row in result["comparison"]
        if row["building_id"] == "bld-library"
    )
    assert db.scalar(select(func.count()).select_from(Telemetry)) == 306
    assert (
        db.scalar(
            text(
                "SELECT count(*) FROM energy_readings e JOIN telemetry t ON e.telemetry_id=t.id "
                "WHERE e.value=t.value AND e.timestamp=t.timestamp AND e.kind=t.metric"
            )
        )
        == 288
    )


@pytest.mark.parametrize(
    "params",
    [
        {"start": "2026-12-02T00:00:00"},
        {"end": "2026-12-02T00:30:00Z"},
        {"start": "2026-12-03T00:00:00Z", "end": "2026-12-02T00:00:00Z"},
        {"start": "2026-10-01T00:00:00Z", "end": "2026-12-02T00:00:00Z"},
    ],
)
def test_energy_rejects_ambiguous_or_invalid_windows(
    client: TestClient, params: dict[str, str]
) -> None:
    assert client.get("/api/v1/energy", params=params).status_code == 422


def test_d03_anomaly_recovery_keeps_history_and_requires_manual_closure(
    client: TestClient, db: Session
) -> None:
    first = trigger(client, "D03")
    assert trigger(client, "D03") == first
    result = client.get("/api/v1/energy?building_id=bld-library").json()["data"]
    assert len(result["anomalies"]) == 1 and result["anomalies"][0]["ratio"] == 2
    anomaly = result["anomalies"][0]
    assert anomaly["unit"] == "kWh" and anomaly["telemetry_id"] == first["sample_ids"][0]
    assert (
        db.get(EnergyReading, anomaly["id"]).value
        == db.get(Telemetry, anomaly["telemetry_id"]).value
    )
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["status"] == "warning"
    alert_id = first["alert_ids"][0]
    assert (
        client.post(
            f"/api/v1/alerts/{alert_id}/actions",
            json={"action": "acknowledge", "note": "已检查用电计划"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/alerts/{alert_id}/actions", json={"action": "resolve", "note": "风险未解除"}
        ).status_code
        == 409
    )
    trigger(client, "D03", "recover")
    updated = client.get("/api/v1/energy?building_id=bld-library").json()["data"]
    assert len(updated["anomalies"]) == 1
    assert updated["anomalies"][0] == anomaly
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["status"] == "normal"
    assert (
        client.post(
            f"/api/v1/alerts/{alert_id}/actions",
            json={"action": "resolve", "note": "正常小时用量已复核"},
        ).status_code
        == 200
    )
    overview = client.get("/api/v1/overview").json()["data"]
    all_energy = client.get("/api/v1/energy").json()["data"]
    assert overview["electricity_kwh"] == all_energy["electricity_kwh"]


def test_energy_quality_staleness_missing_and_zero_are_distinct(
    client: TestClient, db: Session
) -> None:
    trigger(client, "D03")
    before = client.get("/api/v1/alerts").json()["data"]
    for minute, quality in [(600, "bad"), (660, "suspect")]:
        payload = metric_sample("electricity", 0, minute)
        payload["quality"] = quality
        assert client.post("/api/v1/telemetry", json=payload).status_code == 200
    old = metric_sample("electricity", 0, -1800)
    assert client.post("/api/v1/telemetry", json=old).status_code == 200
    assert client.get("/api/v1/alerts").json()["data"] == before
    query = {
        "building_id": "bld-library",
        "start": "2026-11-30T17:00:00Z",
        "end": "2026-11-30T19:00:00Z",
    }
    result = client.get("/api/v1/energy", params=query).json()["data"]
    assert result["electricity_kwh"] == 0 and result["water_m3"] is None
    assert result["electricity_samples"] == 1 and result["expected_samples"] == 2
    assert any(p["electricity_kwh"] == 0 for p in result["points"])
    assert any(p["electricity_kwh"] is None for p in result["points"])
    assert all(p["electricity_baseline_kwh"] is None for p in result["points"])
    assert any("缺少参考基线" in s for s in result["suggestions"])
    bad = client.get(
        "/api/v1/energy",
        params={
            "start": "2026-12-02T09:00:00Z",
            "end": "2026-12-02T10:00:00Z",
            "building_id": "bld-library",
        },
    ).json()["data"]
    assert bad["electricity_kwh"] is None and bad["electricity_samples"] == 0


@pytest.mark.parametrize(
    "changes",
    [{"unit": "kW"}, {"timestamp": "2026-12-02T01:01:00Z"}, {"timestamp": "2026-12-02T01:00:00"}],
)
def test_hourly_energy_rejects_wrong_units_or_time(
    client: TestClient, changes: dict[str, object]
) -> None:
    payload = metric_sample("electricity", 40)
    payload.update(changes)
    assert client.post("/api/v1/telemetry", json=payload).status_code == 422


@pytest.mark.parametrize("metric,below,limit", [("temperature", 74.9, 75), ("power", 89.9, 90)])
def test_device_thresholds_and_latest_good_state(
    client: TestClient, metric: str, below: float, limit: float
) -> None:
    for minute, value in [(1, below), (2, limit)]:
        assert (
            client.post("/api/v1/telemetry", json=metric_sample(metric, value, minute)).status_code
            == 200
        )
        detail = client.get("/api/v1/devices/dev-library-" + metric).json()["data"]
        assert detail["device"]["status"] == ("normal" if minute == 1 else "fault")
        assert detail["device"]["threshold"] == limit
    for minute, quality in [(3, "bad"), (4, "suspect"), (-1, "good")]:
        payload = metric_sample(metric, 10, minute)
        payload["quality"] = quality
        assert client.post("/api/v1/telemetry", json=payload).status_code == 200
    detail = client.get("/api/v1/devices/dev-library-" + metric).json()["data"]
    assert detail["device"]["status"] == "fault" and detail["device"]["value"] == limit
    assert detail["device"]["timestamp"] == "2026-12-02T00:02:00Z"
    assert len(detail["samples"]) == 6 and {r["quality"] for r in detail["samples"]} == {
        "good",
        "bad",
        "suspect",
    }
    assert "检查" in detail["device"]["suggestion"]


def test_d04_shared_multi_risk_recovery_and_metric_type_validation(
    client: TestClient, db: Session
) -> None:
    assert len(client.get("/api/v1/devices").json()["data"]) == 12
    assert len(client.get("/api/v1/devices?building_id=bld-library").json()["data"]) == 2
    payload = metric_sample("temperature", 85, 1)
    payload["object_id"] = "dev-library-power"
    assert client.post("/api/v1/telemetry", json=payload).status_code == 422
    trigger(client, "D03")
    run = trigger(client, "D04")
    assert trigger(client, "D04") == run
    assert len(client.get("/api/v1/devices?status=fault").json()["data"]) == 2
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["status"] == "critical"
    trigger(client, "D04", "recover")
    assert client.get("/api/v1/devices?status=fault").json()["data"] == []
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["status"] == "warning"
    trigger(client, "D02")
    trigger(client, "D02", "recover")
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["status"] == "warning"
    trigger(client, "D03", "recover")
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["status"] == "normal"
    assert len(client.get("/api/v1/alerts?status=active").json()["data"]) == 4
    db.expire_all()
    assert db.get(Device, "dev-library-power").status == "normal"
    assert db.scalar(select(func.count()).select_from(Alert)) == 4
    snapshot = client.get("/api/v1/snapshot").json()["data"]
    assert len(snapshot["devices"]) == 12
    assert client.get("/api/v1/devices/missing").status_code == 404
    assert client.get("/api/v1/devices?building_id=missing").status_code == 404
    assert client.get("/api/v1/energy?building_id=missing").status_code == 404


def test_m2_migration_backfills_m1_energy_without_changing_actual_values(db: Session) -> None:
    values = list(db.scalars(select(EnergyReading.value).order_by(EnergyReading.id)))
    db.close()
    config = Config("alembic.ini")
    command.downgrade(config, "0002")
    db.execute(text("DELETE FROM telemetry WHERE metric IN ('electricity','water')"))
    db.commit()
    assert db.scalar(select(func.count()).select_from(Telemetry)) == 18
    db.close()
    command.upgrade(config, "head")
    command.check(config)
    assert list(db.scalars(select(EnergyReading.value).order_by(EnergyReading.id))) == values
    assert db.scalar(select(func.count()).select_from(Telemetry)) == 306
    assert (
        db.scalar(
            text(
                "SELECT count(*) FROM energy_readings "
                "WHERE telemetry_id IS NULL OR baseline_value IS NULL"
            )
        )
        == 0
    )
    if db.get_bind().dialect.name == "sqlite":
        assert db.execute(text("PRAGMA foreign_key_check")).all() == []
    else:
        assert foreign_key_violations(db) == []
