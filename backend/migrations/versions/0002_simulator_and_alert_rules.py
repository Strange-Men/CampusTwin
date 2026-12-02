"""Persist simulator clock, repeatable operations, and alert rule evidence.

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from app.infrastructure.database import UTCDateTime

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "simulator_state",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("clock", UTCDateTime(), nullable=False),
        sa.Column("paused", sa.Boolean(), nullable=False),
        sa.Column("step_index", sa.Integer(), nullable=False),
        sa.CheckConstraint("id = 'main' AND step_index >= 0", name="ck_simulator_singleton"),
    )
    op.create_table(
        "demo_operations",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("operation", sa.String(40), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
    )
    # SQLite ADD COLUMN preserves inbound alert_actions references and existing rows.
    op.add_column(
        "alerts", sa.Column("rule_version", sa.String(32), nullable=False, server_default="v1")
    )
    op.execute("ALTER TABLE alerts ADD COLUMN trigger_sample_id INTEGER REFERENCES telemetry(id)")
    op.add_column(
        "alerts",
        sa.Column(
            "last_seen_at",
            UTCDateTime(),
            nullable=False,
            server_default="2026-12-02 00:00:00.000000",
        ),
    )
    op.add_column(
        "alerts",
        sa.Column("condition_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.execute("UPDATE alerts SET last_seen_at = created_at")
    op.create_index(
        "uq_alert_active_rule",
        "alerts",
        ["object_id", "rule_code"],
        unique=True,
        sqlite_where=sa.text("status != 'resolved'"),
    )
    # Upgrade an already seeded M0 database without requiring a destructive reset.
    op.execute("""INSERT INTO simulator_state (id, seed, clock, paused, step_index)
        SELECT 'main', 25, MAX(updated_at), 1, 0 FROM buildings HAVING COUNT(*) > 0""")


def downgrade() -> None:
    op.drop_index("uq_alert_active_rule", table_name="alerts")
    # SQLite >=3.35 can drop these independent columns without rebuilding the parent table.
    for name in ("condition_active", "last_seen_at", "trigger_sample_id", "rule_version"):
        op.execute(f"ALTER TABLE alerts DROP COLUMN {name}")
    op.drop_table("demo_operations")
    op.drop_table("simulator_state")
