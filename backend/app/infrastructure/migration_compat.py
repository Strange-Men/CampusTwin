"""Portable interpretation of the frozen SQLite-first 0001–0004 revisions.

Only PostgreSQL DDL emitted by Alembic is adapted; historical source stays intact.
"""

from typing import Any

from alembic.ddl.postgresql import PostgresqlImpl
from sqlalchemy import Index


class CampusPostgresqlImpl(PostgresqlImpl):
    __dialect__ = "postgresql"

    def create_index(self, index: Index, **kw: Any) -> None:
        predicate = index.dialect_options["sqlite"].get("where")
        if predicate is not None and index.dialect_options["postgresql"].get("where") is None:
            index.dialect_options["postgresql"]["where"] = predicate
        super().create_index(index, **kw)

    def execute(self, sql: Any, execution_options: Any = None) -> None:
        # 0002 backfills the same paused=True state, using PostgreSQL's boolean literal.
        if isinstance(sql, str) and sql.startswith("INSERT INTO simulator_state "):
            sql = sql.replace("MAX(updated_at), 1, 0", "MAX(updated_at), TRUE, 0")
        super().execute(sql, execution_options=execution_options)
