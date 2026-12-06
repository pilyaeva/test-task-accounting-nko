"""Store report summary fields in separate columns."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "0002_report_summary_columns"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("reports", sa.Column("indicators_total", sa.Integer()))
    op.add_column("reports", sa.Column("indicators_with_target", sa.Integer()))
    op.add_column("reports", sa.Column("warnings", postgresql.ARRAY(sa.Text())))
    op.execute("""
        UPDATE reports
        SET indicators_total = CAST(summary ->> 'indicators_total' AS INTEGER),
            indicators_with_target = CAST(summary ->> 'indicators_with_target' AS INTEGER),
            warnings = ARRAY(
                SELECT warning
                FROM jsonb_array_elements_text(summary -> 'warnings')
                    WITH ORDINALITY AS item(warning, position)
                ORDER BY position
            )
    """)
    for column in ("indicators_total", "indicators_with_target", "warnings"):
        op.alter_column("reports", column, nullable=False)
    op.drop_column("reports", "summary")


def downgrade() -> None:
    op.add_column("reports", sa.Column("summary", postgresql.JSONB()))
    op.execute("""
        UPDATE reports
        SET summary = jsonb_build_object(
            'indicators_total', indicators_total,
            'indicators_with_target', indicators_with_target,
            'warnings', warnings
        )
    """)
    op.alter_column("reports", "summary", nullable=False)
    for column in ("indicators_total", "indicators_with_target", "warnings"):
        op.drop_column("reports", column)
