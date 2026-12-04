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
    ("bld-library", "图书馆", "文化学习", -25, -20, 18, 14, 19, 5, 800, "校园公共学习与阅读空间"),
    (
        "bld-teaching",
        "第一教学楼",
        "教学科研",
        12,
        -22,
        26,
        12,
        15,
        5,
        1200,
        "日常教学与学术交流中心",
    ),
    ("bld-lab", "创新实验楼", "教学科研", 43, -12, 15, 18, 18, 6, 400, "创新实践与实验教学空间"),
    ("bld-dorm", "学生公寓", "生活服务", -34, 21, 16, 22, 22, 7, 900, "学生生活与住宿空间"),
    ("bld-canteen", "校园餐厅", "生活服务", 2, 28, 22, 14, 9, 3, 600, "校园餐饮与生活服务空间"),
    ("bld-sports", "体育中心", "文体活动", 38, 25, 23, 20, 10, 2, 1000, "体育运动与文体活动场馆"),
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

        session.add(
            NavigationNode(
                id=f"nav-{bid[4:]}",
                campus_id="campus-demo",
                building_id=bid,
                name=f"{name}入口",
                x=x,
                z=z + depth / 2 + 3,
                is_exit=False,
            )
        )
    session.add(
        NavigationNode(
            id="nav-assembly",
            campus_id="campus-demo",
            building_id=None,
            name="南门集合点",
            x=0,
            z=55,
            is_exit=True,
        )
    )
    session.flush()
    nodes = list(session.scalars(select(NavigationNode).where(NavigationNode.is_exit.is_(False))))
    for node in nodes:
        session.add(
            NavigationEdge(
                id=f"edge-{node.id}-assembly",
                from_node_id=node.id,
                to_node_id="nav-assembly",
                distance=round(math.hypot(node.x, node.z - 55), 2),
                accessible=True,
            )
        )
    session.flush()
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
    """Append the M3 outdoor graph; preserve IDs and disable unsafe M0 placeholder edges."""
    if session.get(Campus, "campus-demo") is None:
        return False
    changed = False
    nodes = {n.id: n for n in session.scalars(select(NavigationNode))}
    for ix, x in enumerate((-60.0, -13.0, 65.0)):
        for iz, z in enumerate((-40.0, 5.0, 50.0)):
            node_id = f"nav-grid-{ix}-{iz}"
            if node_id not in nodes:
                node = NavigationNode(
                    id=node_id,
                    campus_id="campus-demo",
                    building_id=None,
                    name=f"{('西侧', '中轴', '东侧')[ix]}{('北路口', '中庭路口', '南路口')[iz]}",
                    x=x,
                    z=z,
                    is_exit=False,
                )
                session.add(node)
                nodes[node_id] = node
                changed = True
    if "nav-west-assembly" not in nodes:
        node = NavigationNode(
            id="nav-west-assembly",
            campus_id="campus-demo",
            building_id=None,
            name="西门集合点",
            x=-65,
            z=65,
            is_exit=True,
        )
        session.add(node)
        nodes[node.id] = node
        changed = True
    session.flush()
    buildings = list(session.scalars(select(Building).order_by(Building.id)))
    edges = list(session.scalars(select(NavigationEdge)))
    pairs = {(e.from_node_id, e.to_node_id) for e in edges}
    edge_ids = {e.id for e in edges}

    def connect(aid: str, bid: str) -> None:
        nonlocal changed
        for start, end in ((aid, bid), (bid, aid)):
            if (start, end) in pairs:
                continue
            a, b = nodes[start], nodes[end]
            edge_id = f"edge-{start}-{end}"
            if edge_id in edge_ids:
                raise ValueError("navigation seed edge ID conflicts with an existing edge")
            edge = NavigationEdge(
                id=edge_id,
                from_node_id=start,
                to_node_id=end,
                distance=math.hypot(a.x - b.x, a.z - b.z),
                accessible=True,
            )
            session.add(edge)
            edges.append(edge)
            pairs.add((start, end))
            edge_ids.add(edge_id)
            changed = True

    for ix in range(3):
        for iz in range(3):
            if ix < 2:
                connect(f"nav-grid-{ix}-{iz}", f"nav-grid-{ix + 1}-{iz}")
            if iz < 2:
                connect(f"nav-grid-{ix}-{iz}", f"nav-grid-{ix}-{iz + 1}")
    grid = [n for n in nodes.values() if n.id.startswith("nav-grid-")]
    for entrance in sorted((n for n in nodes.values() if n.building_id), key=lambda n: n.id):
        candidates = [
            n
            for n in grid
            if n.z >= entrance.z
            and not any(crosses_building(entrance.x, entrance.z, n.x, n.z, b) for b in buildings)
        ]
        for node in sorted(
            candidates, key=lambda n: (math.hypot(n.x - entrance.x, n.z - entrance.z), n.id)
        )[:2]:
            connect(entrance.id, node.id)
    for exit_id in ("nav-assembly", "nav-west-assembly"):
        for ix in range(3):
            connect(exit_id, f"nav-grid-{ix}-2")
    for edge in edges:
        a, b = nodes[edge.from_node_id], nodes[edge.to_node_id]
        if edge.accessible and any(
            crosses_building(a.x, a.z, b.x, b.z, building) for building in buildings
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
