from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_session, make_engine
from app.main import app
from app.services.seed import seed
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture
def db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[Session, None, None]:
    url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    monkeypatch.setenv("CAMPUS_DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = make_engine(url)
    with Session(engine, expire_on_commit=False) as session:
        seed(session)
        session.commit()
        yield session
    engine.dispose()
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
