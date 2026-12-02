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
    factory = sessionmaker(db.bind)
    monkeypatch.setattr("app.infrastructure.simulator_worker.SessionLocal", factory)

    def override() -> Generator[Session, None, None]:
        with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
