"""Emergency lifecycle and first-event alert evidence.

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from app.infrastructure.database import UTCDateTime

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("emergency_events", sa.Column("closed_at", UTCDateTime(), nullable=True))
    op.create_index(
        "uq_emergency_active_building",
        "emergency_events",
        ["building_id"],
        unique=True,
        sqlite_where=sa.text("status = 'active'"),
    )
    op.execute(
        "ALTER TABLE alerts ADD COLUMN trigger_event_id VARCHAR(64) REFERENCES emergency_events(id)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE alerts DROP COLUMN trigger_event_id")
    op.drop_index("uq_emergency_active_building", table_name="emergency_events")
    op.execute("ALTER TABLE emergency_events DROP COLUMN closed_at")
