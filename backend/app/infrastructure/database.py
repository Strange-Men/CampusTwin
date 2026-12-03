from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, Engine, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.infrastructure.config import get_settings


class UTCDateTime(TypeDecorator[datetime]):
    """Aware UTC in Python; SQLite naive UTC / PostgreSQL TIMESTAMPTZ on disk."""

    impl = DateTime
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        return dialect.type_descriptor(DateTime(timezone=dialect.name == "postgresql"))

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include timezone")
        value = value.astimezone(UTC)
        return value.replace(tzinfo=None) if dialect.name == "sqlite" else value

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Base(DeclarativeBase):
    pass


def database_url(url: str) -> str:
    parsed = make_url(url)
    if parsed.drivername in {"postgres", "postgresql"}:
        parsed = parsed.set(drivername="postgresql+psycopg")
    return parsed.render_as_string(hide_password=False)


def make_engine(url: str) -> Engine:
    url = database_url(url)
    if url.startswith("sqlite"):
        engine = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(engine, "connect")
        def sqlite_pragmas(connection: Any, _: Any) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()

        return engine
    return create_engine(
        url,
        pool_size=3,
        max_overflow=2,
        pool_timeout=15,
        pool_recycle=240,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 15, "prepare_threshold": None},
    )


def begin_write(session: Session) -> None:
    """Serialize demo writes before reads, including reset and absent-row creation.

    The transaction-scoped advisory lock works with Neon transaction pooling.
    The state row lock also documents and enforces the shared clock boundary.
    """
    transaction = session.get_transaction()
    if transaction is not None and session.info.get("write_transaction") is transaction:
        return
    if session.get_bind().dialect.name == "sqlite":
        session.execute(text("BEGIN IMMEDIATE"))
    else:
        session.execute(text("SET LOCAL statement_timeout = '15000'"))
        session.execute(text("SELECT pg_advisory_xact_lock(1129598547)"))
        session.execute(text("SELECT id FROM simulator_state WHERE id = 'main' FOR UPDATE"))
    session.info["write_transaction"] = session.get_transaction()


def begin_snapshot(session: Session) -> None:
    if session.get_bind().dialect.name == "sqlite":
        session.execute(text("BEGIN"))
    else:
        session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        session.execute(text("SET LOCAL statement_timeout = '15000'"))


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_session() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        try:
            yield session
        except Exception as exc:
            from app.services.capacity import CapacityError, pause_after_capacity

            session.rollback()
            if isinstance(exc, CapacityError):
                pause_after_capacity(session)
            raise
