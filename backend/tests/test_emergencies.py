import math
from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from alembic.config import Config
from app.domain.contracts import NavigationGraph
from app.domain.models import (
    Alert,
    AlertAction,
    Building,
    DemoOperation,
    EmergencyEvent,
    NavigationEdge,
    NavigationNode,
    SimulationRun,
    SimulatorState,
)
from app.domain.routing import plan_route, segment_hits_circle
from app.services.seed import BASE_TIME, seed
from campus_geometry import (
    BUSINESS_ENTRANCE_IDS,
    NAVIGATION,
    active_crossings,
    obstacles,
    reachable,
    segment_hits_polygon,
)
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_routing import dijkstra


def fire(client: TestClient, key: str = "fire", **params: object) -> dict:
    response = client.post("/api/v1/demo/scenarios/D05", json={"operation_id": key, **params})
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_seed_moves_only_legacy_graph_coordinates(client: TestClient, db: Session) -> None:
    legacy = db.get(NavigationNode, "nav-grid-1-0")
    legacy.x, legacy.z = -13.0, -40.0
    custom = db.get(NavigationNode, "nav-grid-1-1")
    custom.x, custom.z = 3.0, 7.0
    db.commit()
    assert seed(db) is True
    db.refresh(legacy)
    db.refresh(custom)
    assert (legacy.x, legacy.z) == (-7.0, -190.0)
    assert (custom.x, custom.z) == (3.0, 7.0)
    edge = db.get(NavigationEdge, "edge-nav-grid-1-0-nav-grid-1-1")
    assert edge is not None
    assert edge.distance == pytest.approx(math.hypot(-7.0 - 3.0, -190.0 - 7.0), abs=0.01)
    # M7 business entrance positions upgrade once; manually adjusted coordinates stay put.
    positions = {node["id"]: (node["x"], node["z"]) for node in NAVIGATION["nodes"]}
    library = db.get(NavigationNode, "nav-library")
    library.x, library.z = -53.0, 137.0
    manual = db.get(NavigationNode, "nav-teaching")
    manual.x, manual.z = 1.0, 2.0
    db.commit()
    assert seed(db) is True
    db.refresh(library)
    db.refresh(manual)
    assert (library.x, library.z) == positions["nav-library"]
    assert (manual.x, manual.z) == (1.0, 2.0)
    assert seed(db) is False


def test_navigation_seed_is_connected_safe_and_preserves_stable_ids(
    client: TestClient, db: Session
) -> None:
    graph = NavigationGraph.model_validate(client.get("/api/v1/navigation").json()["data"])
    assert len(graph.nodes) == len(NAVIGATION["nodes"])
    assert len([n for n in graph.nodes if n.is_exit]) == 3
    entrance_nodes = [
        n.id for n in graph.nodes if n.id in BUSINESS_ENTRANCE_IDS or n.id.startswith("ent-")
    ]
    assert len(entrance_nodes) == 30
    assert len([n for n in graph.nodes if n.id.startswith("ent-")]) == 24
    for node in graph.nodes:
        if node.id.startswith("ent-"):
            assert node.building_id is None
        if node.id in BUSINESS_ENTRANCE_IDS:
            assert node.building_id is not None
    assert active_crossings(graph.model_dump(mode="json")) == []
    exits = [n.id for n in graph.nodes if n.is_exit]
    reached = {exit_id: reachable(graph.model_dump(mode="json"), exit_id) for exit_id in exits}
    assert set().union(*reached.values()) == {n.id for n in graph.nodes}
    for business_id in BUSINESS_ENTRANCE_IDS:
        for reached_ids in reached.values():
            assert business_id in reached_ids
    assert db.get(NavigationEdge, "edge-nav-library-assembly") is not None
    db.get(Building, "bld-library").description = "preserved"
    db.commit()
    assert seed(db) is False
    assert db.get(Building, "bld-library").description == "preserved"
    # Upgrade an M0 graph in place while preserving existing node IDs and readings.
    legacy_ids = [
        f"edge-nav-{name}-assembly"
        for name in ["library", "teaching", "lab", "dorm", "canteen", "sports"]
    ]
    db.execute(NavigationEdge.__table__.delete().where(NavigationEdge.id.not_in(legacy_ids)))
    db.execute(
        text("DELETE FROM navigation_nodes WHERE id LIKE 'nav-grid-%' OR id='nav-west-assembly'")
    )
    assert seed(db) is True
    assert db.scalar(select(func.count()).select_from(NavigationNode)) == len(NAVIGATION["nodes"])
    assert seed(db) is False


def test_library_reaches_every_gate_without_crossing_a_building(
    client: TestClient,
) -> None:
    graph = NavigationGraph.model_validate(client.get("/api/v1/navigation").json()["data"])
    for exit_id in ("nav-assembly", "nav-east-assembly", "nav-west-assembly"):
        route = plan_route(graph, "nav-library", exit_id, [], [])
        assert route.outcome == "reachable", exit_id
        for a, b in zip(route.points, route.points[1:], strict=False):
            assert not any(
                segment_hits_polygon((a.x, a.z), (b.x, b.z), polygon) for _, polygon in obstacles()
            )


def test_d05_persists_avoiding_route_first_evidence_and_replays(
    client: TestClient, db: Session
) -> None:
    before = client.get("/api/v1/snapshot").json()["data"]
    graph = NavigationGraph.model_validate(before["navigation"])
    first = fire(client, risk_radius=30)
    event, run = first["event"], first["run"]
    assert event["building_id"] == "bld-library" and event["risk_radius"] == 30
    assert run["status"] == "completed" and run["result"]["distance_m"] > 0
    route = run["result"]
    assert route["start_node_id"] == "nav-grid-1-0" and route["requested_blocked_edge_ids"] == []
    assert route["node_ids"][:2] == ["nav-grid-1-0", "nav-grid-1-1"]
    hazard = plan_route(graph, "nav-grid-1-0", "nav-assembly", [], []).hazards
    from app.domain.contracts import RiskCircle

    hazard = [RiskCircle.model_validate(c) for c in route["hazards"]]
    for a, b in zip(route["points"], route["points"][1:], strict=False):
        assert not any(segment_hits_circle(a["x"], a["z"], b["x"], b["z"], c) for c in hazard)
    assert route["distance_m"] == pytest.approx(
        dijkstra(
            graph, route["start_node_id"], route["exit_node_id"], set(route["blocked_edge_ids"])
        )
    )
    assert fire(client, risk_radius=30) == first
    assert (
        client.post(
            "/api/v1/demo/scenarios/D05", json={"operation_id": "fire", "risk_radius": 21}
        ).status_code
        == 409
    )
    snapshot = client.get("/api/v1/snapshot").json()["data"]
    assert len(snapshot["emergencies"]) == len(snapshot["simulation_runs"]) == 1
    alert = client.get("/api/v1/alerts/" + event["alert_id"]).json()["data"]
    assert alert["trigger_event_id"] == event["id"] and alert["trigger_sample_id"] is None
    assert alert["condition_active"] and alert["severity"] == "critical"
    db.expire_all()
    assert db.get(SimulationRun, run["id"]).result == route
    assert db.get(EmergencyEvent, event["id"]).created_at == BASE_TIME.replace(minute=1)
    assert db.get(Alert, event["alert_id"]).trigger_event_id == event["id"]
    assert db.scalar(select(func.count()).select_from(DemoOperation)) == 1


def test_unreachable_rerun_is_persisted_and_old_result_immutable(
    client: TestClient, db: Session
) -> None:
    first = fire(client, risk_radius=30)
    eid = first["event"]["id"]
    response = client.post(
        f"/api/v1/emergencies/{eid}/runs",
        json={"operation_id": "no-path", "start_node_id": "nav-library"},
    )
    assert response.status_code == 200, response.text
    run = response.json()["data"]
    assert run["status"] == "failed" and run["result"]["reason"] == "start_blocked"
    assert run["result"]["points"] == [] and run["result"]["distance_m"] is None
    graph = client.get("/api/v1/navigation").json()["data"]
    blocked = [e["id"] for e in graph["edges"] if e["to_node_id"] == "nav-assembly"]
    disconnected = client.post(
        f"/api/v1/emergencies/{eid}/runs",
        json={"operation_id": "disconnected", "blocked_edge_ids": blocked},
    ).json()["data"]
    assert disconnected["result"]["reason"] == "no_path" and disconnected["result"]["points"] == []
    assert disconnected["result"]["requested_blocked_edge_ids"] == sorted(blocked)
    assert (
        client.get("/api/v1/simulation-runs/" + first["run"]["id"]).json()["data"] == first["run"]
    )
    assert len(client.get(f"/api/v1/emergencies/{eid}/runs").json()["data"]) == 3
    db.expire_all()
    assert db.get(SimulationRun, run["id"]).status == "failed"


def test_close_fire_preserves_device_risk_and_requires_alert_lifecycle(
    client: TestClient, db: Session
) -> None:
    client.post("/api/v1/demo/scenarios/D04", json={"operation_id": "device", "mode": "trigger"})
    first = fire(client)
    eid, aid = first["event"]["id"], first["event"]["alert_id"]
    close = {"operation_id": "close", "note": "结束模拟，保留记录"}
    closed = client.post(f"/api/v1/emergencies/{eid}/close", json=close)
    assert closed.status_code == 200 and closed.json()["data"]["closed_at"]
    assert (
        client.post(f"/api/v1/emergencies/{eid}/close", json=close).json()["data"]
        == closed.json()["data"]
    )
    assert (
        client.post(f"/api/v1/emergencies/{eid}/close", json={"operation_id": "again"}).status_code
        == 409
    )
    assert (
        client.post(f"/api/v1/emergencies/{eid}/runs", json={"operation_id": "after"}).status_code
        == 409
    )
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["status"] == "critical"
    assert (
        client.post("/api/v1/demo/scenarios/D05", json={"operation_id": "pending"}).status_code
        == 409
    )
    for action in ["acknowledge", "resolve"]:
        assert (
            client.post(
                f"/api/v1/alerts/{aid}/actions", json={"action": action, "note": "模拟处置"}
            ).status_code
            == 200
        )
    assert fire(client, "new")["event"]["id"] != eid
    assert (
        client.post(
            "/api/v1/simulator/actions", json={"operation_id": "reset", "action": "reset"}
        ).status_code
        == 200
    )
    db.expire_all()
    for model in [EmergencyEvent, SimulationRun, Alert, AlertAction]:
        assert db.scalar(select(func.count()).select_from(model)) == 0


@pytest.mark.parametrize(
    "params,status",
    [
        ({"start_node_id": "missing"}, 404),
        ({"exit_node_id": "nav-library"}, 422),
        ({"blocked_edge_ids": ["missing"]}, 422),
        ({"building_id": "absent"}, 404),
        ({"risk_radius": 0}, 422),
        ({"risk_radius": 41}, 422),
    ],
)
def test_invalid_d05_rolls_back_every_side_effect(
    client: TestClient, db: Session, params: dict, status: int
) -> None:
    before = client.get("/api/v1/snapshot").json()["data"]
    assert (
        client.post(
            "/api/v1/demo/scenarios/D05", json={"operation_id": "invalid", **params}
        ).status_code
        == status
    )
    assert client.get("/api/v1/snapshot").json()["data"] == before
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(DemoOperation)) == 0


def test_concurrent_fire_retries_and_different_operations(client: TestClient, db: Session) -> None:
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(
            pool.map(
                lambda _: client.post(
                    "/api/v1/demo/scenarios/D05", json={"operation_id": "concurrent"}
                ),
                range(4),
            )
        )
    assert all(r.status_code == 200 for r in responses)
    assert len({r.json()["data"]["run"]["id"] for r in responses}) == 1
    assert client.post("/api/v1/emergencies", json={"operation_id": "other"}).status_code == 409
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(EmergencyEvent)) == 1
    assert db.get(SimulatorState, "main").clock == BASE_TIME.replace(minute=1)
    original = db.scalars(select(EmergencyEvent)).one()
    db.add(
        EmergencyEvent(
            id="duplicate",
            building_id=original.building_id,
            kind="fire",
            status="active",
            risk_radius=20,
            created_at=original.created_at,
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_failed_result_write_rolls_back_event_alert_and_clock(
    client: TestClient, failing_client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services.emergencies import EmergencyService

    def fail(*args: object, **kwargs: object) -> None:
        raise RuntimeError("injected persistence failure")

    monkeypatch.setattr(EmergencyService, "record", fail)
    response = failing_client.post("/api/v1/demo/scenarios/D05", json={"operation_id": "broken"})
    assert response.status_code == 500
    db.expire_all()
    assert db.get(SimulatorState, "main").clock == BASE_TIME
    for model in [EmergencyEvent, SimulationRun, Alert, DemoOperation]:
        assert db.scalar(select(func.count()).select_from(model)) == 0


def test_emergency_migration_roundtrip_preserves_event_run_alert_actions(
    client: TestClient, db: Session
) -> None:
    first = fire(client, risk_radius=30)
    eid = first["event"]["id"]
    client.post(f"/api/v1/emergencies/{eid}/close", json={"operation_id": "close"})
    db.close()
    config = Config("alembic.ini")
    command.downgrade(config, "0003")
    assert db.scalar(text("SELECT count(*) FROM simulation_runs")) == 1
    assert db.scalar(text("SELECT count(*) FROM alert_actions")) == 1
    db.close()
    command.upgrade(config, "head")
    command.check(config)
    assert db.get(SimulationRun, first["run"]["id"]).result == first["run"]["result"]
