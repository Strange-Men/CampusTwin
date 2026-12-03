"""Revocable administrator sessions and real UTC simulation leases."""

import sqlalchemy as sa
from alembic import op
from app.infrastructure.database import UTCDateTime

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("simulator_state", sa.Column("lease_expires_at", UTCDateTime(), nullable=True))
    op.create_table(
        "auth_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("expires_at", UTCDateTime(), nullable=False),
    )
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_auth_sessions_expires_at", table_name="auth_sessions")
    op.drop_table("auth_sessions")
    with op.batch_alter_table("simulator_state") as batch:
        batch.drop_column("lease_expires_at")
