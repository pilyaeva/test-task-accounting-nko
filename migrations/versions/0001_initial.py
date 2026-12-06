"""Initial project accounting schema."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("fpg_grant_id", sa.Text(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("org_size", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.CheckConstraint("end_date >= start_date", name="ck_projects_dates"),
        sa.CheckConstraint("org_size BETWEEN 1 AND 50", name="ck_projects_org_size"),
    )
    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("location", sa.Text()),
        sa.Column("description", sa.Text()),
    )
    op.create_index("ix_events_project_date", "events", ["project_id", "date"])
    op.create_table(
        "event_participants",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), primary_key=True),
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("events.id"), nullable=False),
        sa.Column("pseudonym", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
    )
    op.create_index("ix_event_participants_event_id", "event_participants", ["event_id"])
    op.create_table(
        "event_attachments",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), primary_key=True),
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("events.id"), nullable=False),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("material_type", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
    )
    op.create_index("ix_event_attachments_event_id", "event_attachments", ["event_id"])
    op.create_table(
        "project_change_history",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("field_name", sa.Text(), nullable=False),
        sa.Column("old_value", postgresql.JSONB(), nullable=False),
        sa.Column("new_value", postgresql.JSONB(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_project_change_history_project_timestamp",
        "project_change_history", ["project_id", "timestamp"],
    )
    op.create_table(
        "indicators",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), primary_key=True),
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("events.id"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("indicator_type", sa.Text(), nullable=False),
        sa.Column("value", sa.Numeric(), nullable=False),
        sa.Column("target_value", sa.Numeric()),
        sa.Column("unit", sa.Text(), nullable=False),
        sa.Column("period", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "indicator_type IN ('количественный', 'качественный')", name="ck_indicators_type",
        ),
        sa.CheckConstraint(
            "indicator_type <> 'качественный' OR value BETWEEN 1 AND 5",
            name="ck_indicators_qualitative_value",
        ),
    )
    op.create_index("ix_indicators_event_id", "indicators", ["event_id"])
    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("summary", postgresql.JSONB(), nullable=False),
        sa.Column("completeness_pct", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint("period_end >= period_start", name="ck_reports_dates"),
        sa.CheckConstraint("status IN ('черновик', 'утверждён')", name="ck_reports_status"),
        sa.CheckConstraint("completeness_pct BETWEEN 0 AND 100", name="ck_reports_completeness"),
        sa.CheckConstraint(
            "status <> 'утверждён' OR completeness_pct >= 90", name="ck_reports_approval",
        ),
    )


def downgrade() -> None:
    op.drop_table("reports")
    op.drop_table("indicators")
    op.drop_table("project_change_history")
    op.drop_table("event_attachments")
    op.drop_table("event_participants")
    op.drop_table("events")
    op.drop_table("projects")
