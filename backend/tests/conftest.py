# ruff: noqa: E402
# Isolate before importing app/engine: tests must never consume a developer cloud .env.
import os
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.infrastructure.config import Settings, get_settings

Settings.model_config["env_file"] = None
for key in list(os.environ):
    if key.startswith("CAMPUS_") and key != "CAMPUS_TEST_POSTGRES_URL":
        del os.environ[key]
os.environ.pop("RENDER", None)
os.environ["CAMPUS_DATABASE_URL"] = "sqlite://"
os.environ["CAMPUS_ADMIN_USERNAME"] = "demo-admin"
os.environ["CAMPUS_ADMIN_PASSWORD"] = "TEST_ONLY_CAMPUS_ADMIN_PASSWORD_12345"
os.environ["CAMPUS_SESSION_SECRET"] = "TEST_ONLY_CAMPUS_SESSION_SECRET_1234567890"
get_settings.cache_clear()

from app.infrastructure.database import get_session, make_engine
from app.main import app
from app.services.seed import seed
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture
def db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[Session, None, None]:
    url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    postgres_url = os.environ.get("CAMPUS_TEST_POSTGRES_URL")
    admin_engine = None
    schema = "ct_test_" + uuid.uuid4().hex
    if postgres_url:
        admin_engine = make_engine(postgres_url)
        with admin_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        parsed = make_url(postgres_url)
        url = parsed.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(
            hide_password=False
        )
    engine = None
    try:
        monkeypatch.setenv("CAMPUS_DATABASE_URL", url)
        monkeypatch.setenv("CAMPUS_MIGRATION_DATABASE_URL", url)
        get_settings.cache_clear()
        config = Config("alembic.ini")
        command.upgrade(config, "head")
        engine = make_engine(url)
        with Session(engine, expire_on_commit=False) as session:
            seed(session)
            session.commit()
            yield session
    finally:
        if engine is not None:
            engine.dispose()
        if admin_engine is not None:
            # Generated test-only schema; never clean an existing application schema.
            with admin_engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            admin_engine.dispose()
        get_settings.cache_clear()


@pytest.fixture
def client(db: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    from app.infrastructure.rate_limit import limiter

    limiter.clear()
    factory = sessionmaker(db.bind)
    monkeypatch.setattr("app.infrastructure.simulator_worker.SessionLocal", factory)
    monkeypatch.setattr("app.api.routes.SessionLocal", factory)

    def override() -> Generator[Session, None, None]:
        with factory() as session:
            try:
                yield session
            except Exception as exc:
                from app.services.capacity import CapacityError, pause_after_capacity

                session.rollback()
                if isinstance(exc, CapacityError):
                    pause_after_capacity(session)
                raise

    app.dependency_overrides[get_session] = override
    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/v1/auth/login",
            json={"username": "demo-admin", "password": "TEST_ONLY_CAMPUS_ADMIN_PASSWORD_12345"},
        )
        assert response.status_code == 200
        test_client.headers.update(
            {
                "Authorization": "Bearer " + response.json()["data"]["token"],
                "X-Campus-Confirm": "reset",
            }
        )
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def failing_client(client: TestClient) -> TestClient:
    """Authenticated clone that surfaces injected faults as real 500 responses."""
    from app.main import app

    return TestClient(app, raise_server_exceptions=False, headers=dict(client.headers))
