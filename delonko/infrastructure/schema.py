from sqlalchemy import (
    CheckConstraint, Column, Date, DateTime, ForeignKey, Identity, Index, Integer,
    MetaData, Numeric, SmallInteger, Table, Text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB


metadata = MetaData()
projects = Table(
    "projects", metadata,
    Column("id", Integer, Identity(always=True), primary_key=True),
    Column("name", Text, nullable=False),
    Column("fpg_grant_id", Text, nullable=False),
    Column("start_date", Date, nullable=False),
    Column("end_date", Date, nullable=False),
    Column("org_size", Integer, nullable=False),
    Column("description", Text),
    CheckConstraint("end_date >= start_date", name="ck_projects_dates"),
    CheckConstraint("org_size BETWEEN 1 AND 50", name="ck_projects_org_size"),
)
events = Table(
    "events", metadata,
    Column("id", Integer, Identity(always=True), primary_key=True),
    Column("project_id", ForeignKey("projects.id"), nullable=False),
    Column("title", Text, nullable=False),
    Column("date", Date, nullable=False),
    Column("location", Text),
    Column("description", Text),
    Index("ix_events_project_date", "project_id", "date"),
)
event_participants = Table(
    "event_participants", metadata,
    Column("id", Integer, Identity(always=True), primary_key=True),
    Column("event_id", ForeignKey("events.id"), nullable=False, index=True),
    Column("pseudonym", Text, nullable=False),
    Column("category", Text, nullable=False),
)
event_attachments = Table(
    "event_attachments", metadata,
    Column("id", Integer, Identity(always=True), primary_key=True),
    Column("event_id", ForeignKey("events.id"), nullable=False, index=True),
    Column("file_name", Text, nullable=False),
    Column("material_type", Text, nullable=False),
    Column("url", Text, nullable=False),
)
project_change_history = Table(
    "project_change_history", metadata,
    Column("id", Integer, Identity(always=True), primary_key=True),
    Column("project_id", ForeignKey("projects.id"), nullable=False),
    Column("field_name", Text, nullable=False),
    Column("old_value", JSONB, nullable=False),
    Column("new_value", JSONB, nullable=False),
    Column("timestamp", DateTime(timezone=True), nullable=False),
    Index("ix_project_change_history_project_timestamp", "project_id", "timestamp"),
)
indicators = Table(
    "indicators", metadata,
    Column("id", Integer, Identity(always=True), primary_key=True),
    Column("event_id", ForeignKey("events.id"), nullable=False, index=True),
    Column("name", Text, nullable=False),
    Column("indicator_type", Text, nullable=False),
    Column("value", Numeric, nullable=False),
    Column("target_value", Numeric),
    Column("unit", Text, nullable=False),
    Column("period", Text, nullable=False),
    CheckConstraint(
        "indicator_type IN ('количественный', 'качественный')", name="ck_indicators_type",
    ),
    CheckConstraint(
        "indicator_type <> 'качественный' OR value BETWEEN 1 AND 5",
        name="ck_indicators_qualitative_value",
    ),
)
reports = Table(
    "reports", metadata,
    Column("id", Integer, Identity(always=True), primary_key=True),
    Column("project_id", ForeignKey("projects.id"), nullable=False),
    Column("period_start", Date, nullable=False),
    Column("period_end", Date, nullable=False),
    Column("status", Text, nullable=False),
    Column("indicators_total", Integer, nullable=False),
    Column("indicators_with_target", Integer, nullable=False),
    Column("warnings", ARRAY(Text), nullable=False),
    Column("completeness_pct", SmallInteger, nullable=False),
    CheckConstraint("period_end >= period_start", name="ck_reports_dates"),
    CheckConstraint("status IN ('черновик', 'утверждён')", name="ck_reports_status"),
    CheckConstraint("completeness_pct BETWEEN 0 AND 100", name="ck_reports_completeness"),
    CheckConstraint(
        "status <> 'утверждён' OR completeness_pct >= 90", name="ck_reports_approval",
    ),
)
