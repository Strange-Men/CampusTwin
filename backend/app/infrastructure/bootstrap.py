"""Single-instance startup: validate, migrate, non-destructive seed, then run Uvicorn."""

import json
import os
import time
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.infrastructure.config import get_settings
from app.infrastructure.database import begin_write, make_engine
from app.services.seed import seed

MIGRATION_LOCK = 1129598548


def prepare_database() -> None:
    settings = get_settings()
    settings.validate_runtime()
    engine = make_engine(settings.migration_url)
    try:
        with engine.connect() as connection:
            postgres = connection.dialect.name == "postgresql"
            if postgres:
                # Session locks only on the direct migration connection, never PgBouncer.
                connection.execute(text("SELECT pg_advisory_lock(:key)"), {"key": MIGRATION_LOCK})
                connection.commit()
            try:
                config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
                command.upgrade(config, "head")
                with Session(connection, expire_on_commit=False) as session:
                    begin_write(session)
                    seed(session, settings.demo_seed)
                    session.commit()
            finally:
                if connection.in_transaction():
                    connection.rollback()
                if postgres and not connection.invalidated:
                    connection.execute(
                        text("SELECT pg_advisory_unlock(:key)"), {"key": MIGRATION_LOCK}
                    )
                    connection.commit()
    finally:
        engine.dispose()


def main() -> None:
    settings = get_settings()
    settings.validate_runtime()
    raw_port = os.environ.get("PORT", "8000")
    if not raw_port.isdecimal() or not 1 <= int(raw_port) <= 65535:
        raise RuntimeError("PORT must be an integer from 1 to 65535")
    for attempt in range(1, 4):
        try:
            prepare_database()
            break
        except OperationalError:
            # Only idempotent bootstrap is retried; never replay arbitrary user mutations.
            print(json.dumps({"event": "database_waking", "attempt": attempt}), flush=True)
            if attempt == 3:
                raise RuntimeError("Database bootstrap unavailable after 3 attempts") from None
            time.sleep(attempt * 2)
    print(json.dumps({"event": "bootstrap_ready", "reset": False, "workers": 1}), flush=True)
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(raw_port),
        workers=1,
        access_log=False,
        log_config=None,
    )


if __name__ == "__main__":
    main()
