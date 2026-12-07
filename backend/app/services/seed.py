import argparse
import json
import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.domain.contracts import TelemetryInput
from app.domain.models import (
    Building,
    Campus,
    Device,
    DigitalObject,
    NavigationEdge,
    NavigationNode,
    SimulatorState,
)
from app.infrastructure.config import get_settings
from app.infrastructure.database import Base, SessionLocal, begin_write
from app.services.telemetry import ingest

BASE_TIME = datetime(2026, 12, 2, 0, 0, tzinfo=UTC)
BUILDINGS = [
    (
        "bld-library",
        "图书馆",
        "文化学习",
        -52.68,
        111.84,
        76.44,
        45.45,
        19,
        5,
        800,
        "校园公共学习与阅读空间",
    ),
    (
        "bld-teaching",
        "第一教学楼",
        "教学科研",
        70.15,
        201.23,
        105.36,
        81.51,
        24,
        6,
        1200,
        "日常教学与学术交流中心",
    ),
    (
        "bld-lab",
        "学科实验楼",
        "教学科研",
        143.01,
        316.92,
        85.83,
        63.10,
        24,
        6,
        400,
        "创新实践与实验教学空间",
    ),
    (
        "bld-dorm",
        "学生宿舍一区",
        "生活服务",
        -79.72,
        -23.95,
        83.57,
        67.61,
        23,
        7,
        900,
        "学生生活与住宿空间",
    ),
    (
        "bld-canteen",
        "第一食堂",
        "生活服务",
        -186.30,
        3.29,
        69.49,
        65.73,
        13,
        3,
        600,
        "校园餐饮与生活服务空间",
    ),
    (
        "bld-sports",
        "体育馆",
        "文体活动",
        26.86,
        44.60,
        48.83,
        31.93,
        14,
        2,
        1000,
        "体育运动与文体活动场馆",
    ),
]

# Single source: scripts/build-campus-layout.py writes this file from the M8 catalog.
# It contains the three gates, the road junctions, 30 building entrances and 20 m-spaced
# road samples. Active edges are validated by the builder against all 30 footprints and the
# two lakes; inactive legacy edges keep historical IDs for replay and audit.
NAVIGATION_FILE = Path(__file__).resolve().parent.parent / "data" / "campus-navigation.json"
with NAVIGATION_FILE.open(encoding="utf-8") as handle:
    NAVIGATION = json.load(handle)
NAV_NODES = [
    (
        node["id"],
        node["name"],
        float(node["x"]),
        float(node["z"]),
        bool(node["is_exit"]),
        node.get("building_id"),
    )
    for node in NAVIGATION["nodes"]
]
NAV_EDGES = [
    (
        edge["id"],
        edge["from_node_id"],
        edge["to_node_id"],
        float(edge["distance"]),
        bool(edge["accessible"]),
    )
    for edge in NAVIGATION["edges"]
]


# M3 seed coordinates. Nodes still sitting exactly here are moved to the M8 replica layout
# on upgrade; any operator-adjusted position is left untouched.
LEGACY_POSITIONS = {
    "nav-assembly": (0.0, 55.0),
    "nav-west-assembly": (-65.0, 65.0),
    "nav-library": (-25.0, -10.0),
    "nav-teaching": (12.0, -13.0),
    "nav-lab": (43.0, 0.0),
    "nav-dorm": (-34.0, 35.0),
    "nav-canteen": (2.0, 38.0),
    "nav-sports": (38.0, 38.0),
    "nav-grid-0-0": (-60.0, -40.0),
    "nav-grid-0-1": (-60.0, 5.0),
    "nav-grid-0-2": (-60.0, 50.0),
    "nav-grid-1-0": (-13.0, -40.0),
    "nav-grid-1-1": (-13.0, 5.0),
    "nav-grid-1-2": (-13.0, 50.0),
    "nav-grid-2-0": (65.0, -40.0),
    "nav-grid-2-1": (65.0, 5.0),
    "nav-grid-2-2": (65.0, 50.0),
}

# M7 entrance coordinates. Only the six business entrances still sitting exactly on their
# M7 values are upgraded; IDs stay stable and operator-adjusted coordinates are preserved.
M7_ENTRANCE_POSITIONS = {
    "nav-library": (-53.0, 137.0),
    "nav-teaching": (71.0, 249.0),
    "nav-lab": (99.0, 320.0),
    "nav-sports": (27.0, 66.0),
    "nav-canteen": (-150.0, 10.0),
    "nav-dorm": (-34.0, -20.0),
}


def seed(session: Session, seed_number: int = 25, reset: bool = False) -> bool:
    """One transaction; stable IDs and clock. Existing data is never silently overwritten."""
    if reset:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name != "auth_sessions":
                session.execute(delete(table))
        session.flush()
        session.expunge_all()
        if session.get_bind().dialect.name == "postgresql":
            # Transactional restart, unlike setval; failed reset restores old sequences.
            quote = session.get_bind().dialect.identifier_preparer.quote
            for table_name in ("telemetry", "energy_readings", "alert_actions"):
                schema_name, sequence_name = session.execute(
                    text(
                        "SELECT n.nspname, c.relname FROM pg_class c "
                        "JOIN pg_namespace n ON n.oid = c.relnamespace "
                        "WHERE c.oid = pg_get_serial_sequence(:table_name, 'id')::regclass"
                    ),
                    {"table_name": table_name},
                ).one()
                sequence = f"{quote(schema_name)}.{quote(sequence_name)}"
                session.execute(text(f"ALTER SEQUENCE {sequence} RESTART WITH 1"))
    if session.scalar(select(Campus.id)):
        return ensure_navigation(session)
    rng = random.Random(seed_number)
    session.add(Campus(id="campus-demo", name="CampusTwin 示范校园", timezone="Asia/Shanghai"))
    session.flush()
    session.add(
        SimulatorState(
            id="main",
            seed=seed_number,
            clock=BASE_TIME,
            paused=True,
            step_index=0,
            lease_expires_at=None,
        )
    )
    for bid, name, category, x, z, width, depth, height, floors, capacity, description in BUILDINGS:
        session.add(DigitalObject(id=bid, kind="building"))
        session.flush()
        session.add(
            Building(
                id=bid,
                campus_id="campus-demo",
                name=name,
                category=category,
                description=description,
                x=x,
                z=z,
                width=width,
                depth=depth,
                height=height,
                floors=floors,
                capacity=capacity,
                occupancy=0,
                status="normal",
                updated_at=BASE_TIME,
            )
        )
        session.flush()
        ingest(
            session,
            TelemetryInput(
                source="simulator",
                object_id=bid,
                metric="occupancy",
                value=int(capacity * rng.uniform(0.25, 0.65)),
                unit="person",
                timestamp=BASE_TIME,
                quality="good",
            ),
        )
        for kind, label, metric, value, unit in [
            ("temperature", "环境传感器", "temperature", 26.0, "degC"),
            ("power", "配电监测器", "power", 45.0, "kW"),
        ]:
            did = f"dev-{bid[4:]}-{kind}"
            session.add(DigitalObject(id=did, kind="device"))
            session.flush()
            session.add(
                Device(id=did, building_id=bid, name=f"{name}{label}", kind=kind, status="normal")
            )
            session.flush()
            ingest(
                session,
                TelemetryInput.model_validate(
                    dict(
                        source="simulator",
                        object_id=did,
                        metric=metric,
                        value=value,
                        unit=unit,
                        timestamp=BASE_TIME,
                        quality="good",
                    )
                ),
            )
        for hour in range(24):
            for kind, unit, multiplier in [("electricity", "kWh", 1.0), ("water", "m3", 0.08)]:
                value = round(rng.uniform(20, 60) * multiplier, 2)
                ingest(
                    session,
                    TelemetryInput.model_validate(
                        dict(
                            source="simulator",
                            object_id=bid,
                            metric=kind,
                            value=value,
                            unit=unit,
                            timestamp=BASE_TIME - timedelta(hours=23 - hour),
                            quality="good",
                        )
                    ),
                    energy_baseline=value,
                )

    ensure_navigation(session)
    return True


def ensure_navigation(session: Session) -> bool:
    """Create missing M8 nodes/edges and apply the builder-validated accessibility.

    Node coordinates are only moved when they still equal the M3 or M7 seed values, so an
    operator-adjusted entrance is preserved. Edge distance and accessibility follow the
    generated navigation file; edges outside that file are left untouched.
    """
    if session.get(Campus, "campus-demo") is None:
        return False
    changed = False
    nodes = {n.id: n for n in session.scalars(select(NavigationNode))}
    for node_id, name, x, z, is_exit, building_id in NAV_NODES:
        node = nodes.get(node_id)
        if node is not None:
            current = (round(node.x, 2), round(node.z, 2))
            legacy = LEGACY_POSITIONS.get(node_id)
            m7 = M7_ENTRANCE_POSITIONS.get(node_id)
            if (legacy is not None and current == legacy) or (m7 is not None and current == m7):
                if (node.x, node.z) != (x, z):
                    node.x, node.z = x, z
                    changed = True
            continue
        node = NavigationNode(
            id=node_id,
            campus_id="campus-demo",
            building_id=building_id,
            name=name,
            x=x,
            z=z,
            is_exit=is_exit,
        )
        session.add(node)
        nodes[node_id] = node
        changed = True
    session.flush()
    edges = {e.id: e for e in session.scalars(select(NavigationEdge))}
    for edge_id, start, end, _distance, accessible in NAV_EDGES:
        if start not in nodes or end not in nodes:
            raise ValueError(f"navigation edge {edge_id} references a missing node")
        start_node, end_node = nodes[start], nodes[end]
        distance = round(math.hypot(start_node.x - end_node.x, start_node.z - end_node.z), 2)
        edge = edges.get(edge_id)
        if edge is None:
            session.add(
                NavigationEdge(
                    id=edge_id,
                    from_node_id=start,
                    to_node_id=end,
                    distance=distance,
                    accessible=accessible,
                )
            )
            changed = True
            continue
        if (edge.from_node_id, edge.to_node_id) != (start, end):
            raise ValueError(f"navigation edge {edge_id} changed endpoints")
        if edge.distance != distance:
            edge.distance = distance
            changed = True
        if edge.accessible != accessible:
            edge.accessible = accessible
            changed = True
    session.flush()
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize/reset simulated CampusTwin data")
    parser.add_argument(
        "--reset", action="store_true", help="Delete demo business data before seeding"
    )
    parser.add_argument("--seed", type=int, default=get_settings().demo_seed)
    args = parser.parse_args()
    if args.reset and get_settings().cloud:
        parser.error("Cloud reset requires the authenticated API with explicit confirmation")
    with SessionLocal() as session:
        begin_write(session)
        changed = seed(session, args.seed, args.reset)
        session.commit()
    print(
        "Demo data initialized (source=simulator)" if changed else "Seed already exists; no changes"
    )


if __name__ == "__main__":
    main()
