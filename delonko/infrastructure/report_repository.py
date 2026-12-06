from datetime import date

from sqlalchemy import Connection, RowMapping, insert, select, update

from delonko.application.repositories import ReportDraft, ReportSnapshot, ReportState
from delonko.domain import APPROVED, DRAFT, IndicatorDetails, ReportEvent, ReportIndicator
from delonko.infrastructure.schema import event_attachments, event_participants, events, indicators, reports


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


class SqlReportRepository:
    def __init__(self, connection: Connection):
        self.connection = connection

    def report_source(
        self, project_id: int, start: date, end: date,
    ) -> tuple[list[ReportEvent], list[ReportIndicator]]:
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

        return report_events, report_indicators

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
