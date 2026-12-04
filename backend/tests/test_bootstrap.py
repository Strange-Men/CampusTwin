import json
import logging
import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, cast

import httpx
from alembic import command
from alembic.config import Config
from app.infrastructure.bootstrap import prepare_database
from app.infrastructure.database import get_session
from app.infrastructure.logging import CloudFormatter
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session


def test_bootstrap_preserves_existing_business_data(client: TestClient, db: Session) -> None:
    assert (
        client.post(
            "/api/v1/demo/scenarios/D02", json={"operation_id": "bootstrap-risk", "mode": "trigger"}
        ).status_code
        == 200
    )
    before = client.get("/api/v1/snapshot").json()["data"]
    db.close()
    prepare_database()
    prepare_database()
    assert client.get("/api/v1/snapshot").json()["data"] == before


def test_liveness_never_queries_database(client: TestClient) -> None:
    class ForbiddenDatabase:
        def __getattr__(self, name: str) -> Any:
            raise AssertionError("Liveness queried database: " + name)

    def unavailable() -> Any:
        yield cast(Session, ForbiddenDatabase())

    original = app.dependency_overrides[get_session]
    app.dependency_overrides[get_session] = unavailable
    try:
        response = client.get("/api/v1/live")
        assert response.status_code == 200
        assert response.json()["data"] == {"status": "ok", "process": "alive"}
    finally:
        app.dependency_overrides[get_session] = original


def test_cloud_logs_exclude_headers_queries_and_exception_details() -> None:
    error = RuntimeError("SECRET_EXCEPTION_BODY")
    record = logging.LogRecord(
        "campustwin", logging.ERROR, "", 1, "request", (), (RuntimeError, error, None)
    )
    record.request_id = "safe-id"
    record.route = "/api/v1/auth/login"
    record.headers = {"Authorization": "Bearer SECRET_TOKEN"}
    record.query_string = "password=SECRET_QUERY"
    record.connection_string = "postgresql://user:SECRET_DATABASE@host/db"
    result = CloudFormatter().format(record)
    assert "SECRET_" not in result
    assert json.loads(result)["request_id"] == "safe-id"
    assert json.loads(result)["route"] == "/api/v1/auth/login"


@contextmanager
def bootstrap_server(url: str, log: Path) -> Any:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    env = os.environ.copy()
    env.update(
        PORT=str(port),
        CAMPUS_DEPLOYMENT="local",
        CAMPUS_DATABASE_URL=url,
        CAMPUS_MIGRATION_DATABASE_URL=url,
        CAMPUS_ADMIN_PASSWORD="TEST_ONLY_BOOTSTRAP_PASSWORD_12345",
        CAMPUS_SESSION_SECRET="TEST_ONLY_BOOTSTRAP_SESSION_SECRET_12345",
        PYTHONUTF8="1",
    )
    env.pop("RENDER", None)
    with log.open("w", encoding="utf-8") as stream:
        process = subprocess.Popen(
            [sys.executable, "-m", "app.infrastructure.bootstrap"],
            env=env,
            stdout=stream,
            stderr=stream,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    endpoint = f"http://127.0.0.1:{port}/api/v1"
    try:
        with httpx.Client(timeout=2) as client:
            for _ in range(100):
                assert process.poll() is None, "Owned bootstrap process exited; inspect test log"
                try:
                    if client.get(endpoint + "/live").status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.2)
            else:
                raise AssertionError("Owned bootstrap process did not become ready")
            yield client, endpoint
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def test_real_bootstrap_initializes_empty_database_and_keeps_data_after_restart(
    db: Session, tmp_path: Path
) -> None:
    engine = db.get_bind()
    url = engine.url.render_as_string(hide_password=False)
    db.close()
    command.downgrade(Config("alembic.ini"), "base")
    with bootstrap_server(url, tmp_path / "first.log") as (client, endpoint):
        assert client.get(endpoint + "/health").json()["data"]["database"] == "ready"
        assert len(client.get(endpoint + "/buildings").json()["data"]) == 6
        assert len(client.get(endpoint + "/devices").json()["data"]) == 12
        db.execute(
            text("UPDATE buildings SET description = :marker WHERE id = 'bld-library'"),
            {"marker": "M6 persistence marker"},
        )
        db.commit()
    with bootstrap_server(url, tmp_path / "second.log") as (client, endpoint):
        building = client.get(endpoint + "/buildings/bld-library").json()["data"]
        assert building["description"] == "M6 persistence marker"
        assert client.get(endpoint + "/simulator").json()["data"]["paused"] is True
