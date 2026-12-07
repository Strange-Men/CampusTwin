from app.domain.models import Building, NavigationNode, Telemetry
from campus_geometry import BUSINESS_ENTRANCE_IDS
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def test_guide_uses_shared_building_metadata_navigation_and_is_read_only(
    client: TestClient, db: Session
) -> None:
    before = client.get("/api/v1/snapshot").json()["data"]
    response = client.get("/api/v1/guide")
    assert response.status_code == 200, response.text
    plan = response.json()["data"]
    assert len(plan["stops"]) == 6 and len(plan["legs"]) == 7
    assert {stop["node_id"] for stop in plan["stops"]} == BUSINESS_ENTRANCE_IDS
    assert not {stop["node_id"] for stop in plan["stops"]} & {
        node["id"] for node in before["navigation"]["nodes"] if node["id"].startswith("ent-")
    }
    assert plan["blocked_legs"] == 0 and plan["distance_m"] > 0
    nodes = {n["id"]: n for n in before["navigation"]["nodes"]}
    pairs = {
        (e["from_node_id"], e["to_node_id"])
        for e in before["navigation"]["edges"]
        if e["accessible"]
    }
    for stop in plan["stops"]:
        building = client.get("/api/v1/buildings/" + stop["building"]["id"]).json()["data"]
        assert stop["building"] == building
        assert nodes[stop["node_id"]]["building_id"] == building["id"]
    for leg in plan["legs"]:
        ids = [p["node_id"] for p in leg["points"]]
        assert ids[0] == leg["from_node_id"] and ids[-1] == leg["target_node_id"]
        assert all((a, b) in pairs for a, b in zip(ids, ids[1:], strict=False))
    assert client.get("/api/v1/snapshot").json()["data"] == before
    assert db.scalar(select(func.count()).select_from(Telemetry)) == 306
    db.get(Building, "bld-library").description = "数据库中的导览介绍"
    db.commit()
    assert (
        client.get("/api/v1/guide").json()["data"]["stops"][0]["building"]["description"]
        == "数据库中的导览介绍"
    )


def test_guide_respects_active_fire_and_recovers_without_rewriting_history(
    client: TestClient,
) -> None:
    event = client.post(
        "/api/v1/demo/scenarios/D05", json={"operation_id": "fire", "risk_radius": 30}
    ).json()["data"]["event"]
    blocked = client.get("/api/v1/guide").json()["data"]
    assert blocked["blocked_legs"] >= 2 and blocked["distance_m"] is None
    assert all(
        leg["points"] == [] and leg["distance_m"] is None
        for leg in blocked["legs"]
        if leg["outcome"] == "unreachable"
    )
    assert blocked["stops"][0]["building"]["status"] == "critical"
    client.post("/api/v1/emergencies/" + event["id"] + "/close", json={"operation_id": "close"})
    assert client.get("/api/v1/guide").json()["data"]["blocked_legs"] == 0


def test_guide_missing_entry_fails_without_fabricating_path(
    client: TestClient, db: Session
) -> None:
    node = db.get(NavigationNode, "nav-library")
    node.building_id = None
    db.commit()
    response = client.get("/api/v1/guide")
    assert response.status_code == 503 and response.json()["error"]["code"] == "GUIDE_UNAVAILABLE"


def test_d03_writes_complete_campus_hour_through_unified_ingest(
    client: TestClient, db: Session
) -> None:
    for mode in ["trigger", "recover"]:
        response = client.post(
            "/api/v1/demo/scenarios/D03", json={"operation_id": mode, "mode": mode}
        )
        assert response.status_code == 200, response.text
        result = response.json()["data"]
        assert len(result["sample_ids"]) == 12
        readings = list(db.scalars(select(Telemetry).where(Telemetry.id.in_(result["sample_ids"]))))
        assert len({(s.object_id, s.metric) for s in readings}) == 12
        assert {s.timestamp.isoformat() for s in readings} == {
            result["simulator"]["clock"].replace("Z", "+00:00")
        }
        data = client.get("/api/v1/energy").json()["data"]
        assert data["electricity_samples"] == data["water_samples"] == data["expected_samples"]
        assert data["points"][-1]["electricity_samples"] == data["points"][-1]["water_samples"] == 6
    assert client.get("/api/v1/buildings/bld-library").json()["data"]["status"] == "normal"
