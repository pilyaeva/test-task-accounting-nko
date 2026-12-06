from contextlib import contextmanager
from dataclasses import asdict, fields
from datetime import date
from typing import Iterator

from sqlalchemy import Connection, Engine, RowMapping, func, insert, select, update

from delonko.application import (
    EventListing, ProjectChange, ProjectValue, ReportDraft, ReportSnapshot, ReportState,
)
from delonko.domain import (
    APPROVED, DRAFT, EventDetails, IndicatorDetails, ProjectCard, ReportEvent,
    ReportIndicator,
)
from delonko.infrastructure.schema import (
    event_attachments, event_participants, events, indicators, project_change_history,
    projects, reports,
)


project_columns = tuple(projects.c[field.name] for field in fields(ProjectCard))


def report_snapshot(row: RowMapping) -> ReportSnapshot:
    return ReportSnapshot(
        id=row["id"], project_id=row["project_id"],
        period_start=row["period_start"], period_end=row["period_end"],
        status=row["status"], completeness_pct=row["completeness_pct"],
        summary={
            "indicators_total": row["indicators_total"],
            "indicators_with_target": row["indicators_with_target"],
            "warnings": row["warnings"],
        },
    )


def json_project_value(value: ProjectValue) -> str | int | None:
    return value.isoformat() if isinstance(value, date) else value


class SqlRepository:
    def __init__(self, connection: Connection):
        self.connection = connection

    def create_project(self, card: ProjectCard) -> int:
        return self.connection.scalar(insert(projects).values(**asdict(card)).returning(projects.c.id))

    def project_exists(self, project_id: int) -> bool:
        query = select(projects.c.id).where(projects.c.id == project_id)
        return self.connection.scalar(query) is not None

    def get_project(self, project_id: int, *, for_update: bool = False) -> ProjectCard | None:
        query = select(*project_columns).where(projects.c.id == project_id)
        if for_update:
            query = query.with_for_update()
        row = self.connection.execute(query).mappings().one_or_none()
        return ProjectCard(**row) if row is not None else None

    def lock_project(self, project_id: int) -> ProjectCard | None:
        return self.get_project(project_id, for_update=True)

    def update_project(
        self, project_id: int, card: ProjectCard, changes: list[ProjectChange],
    ) -> None:
        self.connection.execute(insert(project_change_history), [
            {
                "project_id": project_id,
                "field_name": change.field_name,
                "old_value": json_project_value(change.old_value),
                "new_value": json_project_value(change.new_value),
                "timestamp": change.timestamp,
            }
            for change in changes
        ])
        self.connection.execute(
            update(projects).where(projects.c.id == project_id).values(**asdict(card)),
        )

    def create_event(self, project_id: int, event: EventDetails) -> tuple[int, int]:
        event_id = self.connection.scalar(insert(events).values(
            project_id=project_id, title=event.title, date=event.date,
            location=event.location, description=event.description,
        ).returning(events.c.id))
        if event.participants:
            self.connection.execute(insert(event_participants), [
                {"event_id": event_id, **asdict(participant)}
                for participant in event.participants
            ])
        if event.attachments:
            self.connection.execute(insert(event_attachments), [
                {"event_id": event_id, **asdict(attachment)}
                for attachment in event.attachments
            ])
        count = self.connection.execute(select(func.count()).where(
            event_participants.c.event_id == event_id,
        )).scalar_one()
        return event_id, count

    def list_events(self, project_id: int) -> list[EventListing]:
        participant_count = select(func.count()).where(
            event_participants.c.event_id == events.c.id,
        ).scalar_subquery()
        query = select(
            events.c.id, events.c.title, events.c.date, events.c.location, events.c.description,
            participant_count.label("participant_count"),
        ).where(events.c.project_id == project_id).order_by(events.c.date, events.c.id)
        return [EventListing(**row) for row in self.connection.execute(query).mappings()]

    def event_belongs_to_project(self, project_id: int, event_id: int) -> bool:
        query = select(events.c.id).where(events.c.project_id == project_id, events.c.id == event_id)
        return self.connection.scalar(query) is not None

    def create_indicator(self, indicator: IndicatorDetails) -> int:
        query = insert(indicators).values(**asdict(indicator)).returning(indicators.c.id)
        return self.connection.scalar(query)

    def report_source(
        self, project_id: int, start: date, end: date,
    ) -> tuple[ProjectCard | None, list[ReportEvent], list[ReportIndicator]]:
        project = self.get_project(project_id)
        if project is None:
            return None, [], []

        within_period = (events.c.project_id == project_id, events.c.date.between(start, end))
        has_participants = select(event_participants.c.id).where(
            event_participants.c.event_id == events.c.id,
        ).exists()
        has_attachments = select(event_attachments.c.id).where(
            event_attachments.c.event_id == events.c.id,
        ).exists()
        event_query = select(
            events.c.id, events.c.title, events.c.date, events.c.description,
            has_participants.label("has_participants"), has_attachments.label("has_attachments"),
        ).where(*within_period)
        report_events = [ReportEvent(**row) for row in self.connection.execute(event_query).mappings()]

        indicator_query = select(indicators).join(events).where(*within_period)
        report_indicators = []
        for row in self.connection.execute(indicator_query).mappings():
            data = dict(row)
            indicator_id = data.pop("id")
            report_indicators.append(ReportIndicator(indicator_id, IndicatorDetails(**data)))

        return project, report_events, report_indicators

    def create_report(self, draft: ReportDraft) -> ReportSnapshot:
        query = insert(reports).values(
            project_id=draft.project_id, period_start=draft.period_start, period_end=draft.period_end,
            status=DRAFT, completeness_pct=draft.completeness_pct, **draft.summary,
        ).returning(*reports.c)
        return report_snapshot(self.connection.execute(query).mappings().one())

    def get_report(self, report_id: int) -> ReportSnapshot | None:
        query = select(reports).where(reports.c.id == report_id)
        row = self.connection.execute(query).mappings().one_or_none()
        return report_snapshot(row) if row is not None else None

    def lock_report(self, report_id: int) -> ReportState | None:
        query = select(reports.c.status, reports.c.completeness_pct).where(
            reports.c.id == report_id,
        ).with_for_update()
        row = self.connection.execute(query).one_or_none()
        return ReportState(*row) if row is not None else None

    def approve_report(self, report_id: int) -> None:
        self.connection.execute(
            update(reports).where(reports.c.id == report_id).values(status=APPROVED),
        )


class Database:
    def __init__(self, engine: Engine):
        self.engine = engine

    @contextmanager
    def transaction(self, *, consistent_snapshot: bool = False) -> Iterator[SqlRepository]:
        with self.engine.connect() as connection:
            if consistent_snapshot:
                connection = connection.execution_options(isolation_level="REPEATABLE READ")
            with connection.begin():
                yield SqlRepository(connection)
