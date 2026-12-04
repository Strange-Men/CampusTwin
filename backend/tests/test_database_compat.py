from datetime import UTC, datetime, timedelta, timezone

import pytest
from app.domain.models import Building, SimulatorState, Telemetry
from app.infrastructure.database import begin_snapshot, begin_write, make_engine
from app.services.seed import BASE_TIME, seed
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session


def test_utc_roundtrip_and_partial_indexes(db: Session) -> None:
    building = db.get(Building, "bld-library")
    assert building is not None
    instant = datetime(2026, 12, 2, 13, 8, 9, 123456, tzinfo=timezone(timedelta(hours=8)))
    building.updated_at = instant
    db.commit()
    db.expire_all()
    assert db.get(Building, "bld-library").updated_at == instant.astimezone(UTC)
    for table, name in (
        ("alerts", "uq_alert_active_rule"),
        ("emergency_events", "uq_emergency_active_building"),
    ):
        indexes = inspect(db.get_bind()).get_indexes(table)
        index = next(index for index in indexes if index["name"] == name)
        assert index["unique"]
        dialect = db.get_bind().dialect.name
        assert index["dialect_options"][dialect + "_where"] is not None


def test_reset_preserves_deterministic_sample_ids_and_rollback(db: Session) -> None:
    before = list(db.scalars(select(Telemetry.id).order_by(Telemetry.id)))
    assert before == list(range(1, 307))
    assert seed(db, reset=True)
    db.rollback()
    assert list(db.scalars(select(Telemetry.id).order_by(Telemetry.id))) == before
    assert seed(db, reset=True)
    db.commit()
    assert db.scalar(select(func.max(Telemetry.id))) == 306


def test_write_transaction_rolls_back_clock_and_building(db: Session) -> None:
    db.close()
    begin_write(db)
    state = db.get(SimulatorState, "main")
    building = db.get(Building, "bld-library")
    before = building.occupancy
    state.clock += timedelta(minutes=1)
    building.occupancy = 1000
    db.flush()
    db.rollback()
    assert db.get(SimulatorState, "main").clock == BASE_TIME
    assert db.get(Building, "bld-library").occupancy == before


def test_postgres_snapshot_is_atomic_during_committed_write(db: Session) -> None:
    engine = db.get_bind()
    if engine.dialect.name != "postgresql":
        pytest.skip("PostgreSQL MVCC; SQLite snapshot covered by original business suite")
    db.close()
    begin_snapshot(db)
    old = db.get(Building, "bld-library").occupancy
    with Session(engine) as writer:
        begin_write(writer)
        writer.get(Building, "bld-library").occupancy = old + 1
        writer.commit()
    db.expire_all()
    assert db.get(Building, "bld-library").occupancy == old
    db.rollback()
    assert db.get(Building, "bld-library").occupancy == old + 1


def test_postgres_pool_recovers_own_terminated_connection(db: Session) -> None:
    engine = db.get_bind()
    if engine.dialect.name != "postgresql":
        pytest.skip("PostgreSQL connection recovery")
    db.close()
    with engine.connect() as connection:
        owned_pid = connection.scalar(text("SELECT pg_backend_pid()"))
    # Terminate only the connection just created by this isolated test.
    other_engine = make_engine(engine.url.render_as_string(hide_password=False))
    try:
        with other_engine.connect() as connection:
            assert connection.scalar(text("SELECT pg_terminate_backend(:pid)"), {"pid": owned_pid})
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT pg_backend_pid()")) != owned_pid
            assert connection.scalar(text("SELECT 1")) == 1
    finally:
        other_engine.dispose()
