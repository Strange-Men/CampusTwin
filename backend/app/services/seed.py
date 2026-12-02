import argparse
import math
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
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
from app.infrastructure.database import Base, SessionLocal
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
            session.execute(delete(table))
        session.flush()
        session.expunge_all()
    if session.scalar(select(Campus.id)):
        return False
    rng = random.Random(seed_number)
    session.add(Campus(id="campus-demo", name="CampusTwin 示范校园", timezone="Asia/Shanghai"))
    session.flush()
    session.add(
        SimulatorState(id="main", seed=seed_number, clock=BASE_TIME, paused=True, step_index=0)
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
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize/reset simulated CampusTwin data")
    parser.add_argument(
        "--reset", action="store_true", help="Delete demo business data before seeding"
    )
    parser.add_argument("--seed", type=int, default=get_settings().demo_seed)
    args = parser.parse_args()
    with SessionLocal.begin() as session:
        changed = seed(session, args.seed, args.reset)
    print(
        "Demo data initialized (source=simulator)" if changed else "Seed already exists; no changes"
    )


if __name__ == "__main__":
    main()
