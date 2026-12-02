"""Add traceable hourly energy baselines and quality.

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("energy_readings", sa.Column("baseline_value", sa.Float(), nullable=True))
    op.add_column(
        "energy_readings",
        sa.Column("quality", sa.String(16), nullable=False, server_default="good"),
    )
    op.add_column("energy_readings", sa.Column("telemetry_id", sa.Integer(), nullable=True))
    # Retain actual M0/M1 interval values and link them to the unified sample audit.
    op.execute("""UPDATE energy_readings SET baseline_value = (
        SELECT AVG(ref.value) FROM energy_readings ref
        WHERE ref.building_id = energy_readings.building_id AND ref.kind = energy_readings.kind)
    """)
    op.execute("""INSERT INTO telemetry (source, object_id, metric, value, unit, timestamp, quality)
        SELECT e.source, e.building_id, e.kind, e.value, e.unit, e.timestamp, 'good'
        FROM energy_readings e WHERE NOT EXISTS (
            SELECT 1 FROM telemetry t WHERE t.source=e.source AND t.object_id=e.building_id
                AND t.metric=e.kind AND t.timestamp=e.timestamp)
    """)
    op.execute("""UPDATE energy_readings SET telemetry_id = (
        SELECT t.id FROM telemetry t WHERE t.source=energy_readings.source
            AND t.object_id=energy_readings.building_id AND t.metric=energy_readings.kind
            AND t.timestamp=energy_readings.timestamp)
    """)
    op.execute("""UPDATE energy_readings SET quality = (
        SELECT t.quality FROM telemetry t WHERE t.id=energy_readings.telemetry_id)
    """)
    # No table references energy_readings, so its batch rebuild preserves all inbound parents.
    with op.batch_alter_table("energy_readings") as batch:
        batch.alter_column("telemetry_id", existing_type=sa.Integer(), nullable=False)
        batch.create_foreign_key("fk_energy_telemetry", "telemetry", ["telemetry_id"], ["id"])
        batch.create_unique_constraint("uq_energy_telemetry", ["telemetry_id"])
        batch.create_check_constraint("ck_energy_baseline", "baseline_value >= 0")
        batch.create_check_constraint("ck_energy_quality", "quality IN ('good','suspect','bad')")


def downgrade() -> None:
    with op.batch_alter_table("energy_readings") as batch:
        batch.drop_constraint("fk_energy_telemetry", type_="foreignkey")
        batch.drop_constraint("uq_energy_telemetry", type_="unique")
        batch.drop_constraint("ck_energy_baseline", type_="check")
        batch.drop_constraint("ck_energy_quality", type_="check")
        for name in ("telemetry_id", "quality", "baseline_value"):
            batch.drop_column(name)
    # Unified audit rows are deliberately retained on downgrade.
