import argparse
import math
import random
from datetime import UTC, datetime, timedelta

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

# Schematic outdoor navigation graph aligned to the traced campus replica (metres).
# Six business entrances, three gates and eleven junctions keep every entrance connected
# to the south gate; routes never cross a business footprint or the two lakes.
NAV_NODES = [
    ("nav-assembly", "南门集合点", 67.0, 363.0, True, None),
    ("nav-west-assembly", "西门集合点", -151.0, 239.0, True, None),
    ("nav-east-assembly", "东门集合点", 251.0, -221.0, True, None),
    ("nav-library", "图书馆入口", -53.0, 137.0, False, "bld-library"),
    ("nav-teaching", "第一教学楼入口", 71.0, 249.0, False, "bld-teaching"),
    ("nav-lab", "学科实验楼入口", 99.0, 320.0, False, "bld-lab"),
    ("nav-sports", "体育馆入口", 27.0, 66.0, False, "bld-sports"),
    ("nav-canteen", "第一食堂入口", -150.0, 10.0, False, "bld-canteen"),
    ("nav-dorm", "学生宿舍一区入口", -34.0, -20.0, False, "bld-dorm"),
    ("nav-south-plaza", "南门广场路口", 64.0, 296.0, False, None),
    ("nav-east-plaza", "东侧广场路口", 146.0, 252.0, False, None),
    ("nav-grid-0-0", "西环北路口", -140.0, 180.0, False, None),
    ("nav-grid-0-1", "西环南路口", -120.0, 70.0, False, None),
    ("nav-grid-0-2", "西连接路口", -70.0, 170.0, False, None),
    ("nav-grid-1-0", "中轴北路口", -7.0, -190.0, False, None),
    ("nav-grid-1-1", "中轴中路口", -7.0, -84.0, False, None),
    ("nav-grid-1-2", "中轴南路口", -7.0, 160.0, False, None),
    ("nav-grid-2-0", "东环北路口", 215.0, -160.0, False, None),
    ("nav-grid-2-1", "东环中路口", 215.0, 130.0, False, None),
    ("nav-grid-2-2", "东环南路口", 215.0, 300.0, False, None),
]


# M3 seed coordinates. Nodes still sitting exactly here are moved to the M7 replica layout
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

NAV_LINKS = [
    ("nav-assembly", "nav-south-plaza"),
    ("nav-south-plaza", "nav-teaching"),
    ("nav-south-plaza", "nav-lab"),
    ("nav-south-plaza", "nav-east-plaza"),
    ("nav-south-plaza", "nav-grid-0-2"),
    ("nav-east-plaza", "nav-grid-2-2"),
    ("nav-grid-2-2", "nav-grid-2-1"),
    ("nav-grid-2-1", "nav-grid-2-0"),
    ("nav-grid-2-0", "nav-east-assembly"),
    ("nav-grid-2-1", "nav-grid-1-2"),
    ("nav-grid-1-2", "nav-grid-1-1"),
    ("nav-grid-1-1", "nav-grid-1-0"),
    ("nav-grid-1-2", "nav-grid-0-2"),
    ("nav-grid-0-2", "nav-grid-0-0"),
    ("nav-grid-0-0", "nav-west-assembly"),
    ("nav-grid-0-0", "nav-grid-0-1"),
    ("nav-grid-0-1", "nav-canteen"),
    ("nav-grid-0-2", "nav-library"),
    ("nav-grid-1-2", "nav-sports"),
    ("nav-grid-1-1", "nav-dorm"),
]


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


def crosses_building(ax: float, az: float, bx: float, bz: float, building: Building) -> bool:
    low, high = 0.0, 1.0
    for origin, delta, minimum, maximum in (
        (ax, bx - ax, building.x - building.width / 2 - 0.7, building.x + building.width / 2 + 0.7),
        (az, bz - az, building.z - building.depth / 2 - 0.7, building.z + building.depth / 2 + 0.7),
    ):
        if not delta:
            if not minimum <= origin <= maximum:
                return False
        else:
            enter, leave = sorted(((minimum - origin) / delta, (maximum - origin) / delta))
            low, high = max(low, enter), min(high, leave)
            if low > high:
                return False
    return True


def ensure_navigation(session: Session) -> bool:
    """Create missing nodes/edges of the schematic graph; never overwrite existing records.

    Existing node coordinates are preserved so an upgrade does not rewrite operator data.
    Accessible edges that would cross a business building are disabled in place.
    """
    if session.get(Campus, "campus-demo") is None:
        return False
    changed = False
    moved: set[str] = set()
    nodes = {n.id: n for n in session.scalars(select(NavigationNode))}
    for node_id, name, x, z, is_exit, building_id in NAV_NODES:
        if node_id in nodes:
            existing = nodes[node_id]
            legacy = LEGACY_POSITIONS.get(node_id)
            if legacy and (round(existing.x, 2), round(existing.z, 2)) == legacy:
                existing.x, existing.z = x, z
                moved.add(node_id)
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
    pairs = {(e.from_node_id, e.to_node_id) for e in edges.values()}

    def connect(a_id: str, b_id: str) -> None:
        nonlocal changed
        for start, end in ((a_id, b_id), (b_id, a_id)):
            if (start, end) in pairs:
                continue
            edge_id = f"edge-{start}-{end}"
            if edge_id in edges:
                raise ValueError("navigation seed edge ID conflicts with an existing edge")
            a, b = nodes[start], nodes[end]
            edge = NavigationEdge(
                id=edge_id,
                from_node_id=start,
                to_node_id=end,
                distance=round(math.hypot(a.x - b.x, a.z - b.z), 2),
                accessible=True,
            )
            session.add(edge)
            edges[edge_id] = edge
            pairs.add((start, end))
            changed = True

    for a, b in NAV_LINKS:
        connect(a, b)
    # M0 evidence edges keep their historical IDs (edge-nav-library-assembly, ...); they
    # are disabled below when the straight line is unsafe. Historical runs reference them.
    for node_id, _name, _x, _z, _exit, building_id in NAV_NODES:
        if not building_id or (node_id, "nav-assembly") in pairs:
            continue
        legacy_id = f"edge-{node_id}-assembly"
        if legacy_id in edges:
            continue
        start_node, end_node = nodes[node_id], nodes["nav-assembly"]
        edge = NavigationEdge(
            id=legacy_id,
            from_node_id=node_id,
            to_node_id="nav-assembly",
            distance=round(math.hypot(start_node.x - end_node.x, start_node.z - end_node.z), 2),
            accessible=True,
        )
        session.add(edge)
        edges[legacy_id] = edge
        pairs.add((node_id, "nav-assembly"))
        changed = True
    session.flush()
    for edge in edges.values():
        if not (moved & {edge.from_node_id, edge.to_node_id}):
            continue
        start_node = nodes[edge.from_node_id]
        end_node = nodes[edge.to_node_id]
        edge.distance = round(math.hypot(start_node.x - end_node.x, start_node.z - end_node.z), 2)
    buildings = list(session.scalars(select(Building)))
    for edge in edges.values():
        start_node = nodes[edge.from_node_id]
        end_node = nodes[edge.to_node_id]
        if edge.accessible and any(
            crosses_building(start_node.x, start_node.z, end_node.x, end_node.z, building)
            for building in buildings
        ):
            edge.accessible = False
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
