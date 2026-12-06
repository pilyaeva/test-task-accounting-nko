from contextlib import AbstractContextManager
from dataclasses import dataclass, fields
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Protocol

from delonko.domain import (
    APPROVAL_THRESHOLD,
    APPROVED,
    DRAFT,
    EventDetails,
    IndicatorDetails,
    ProjectCard,
    ReportEvent,
    ReportIndicator,
    ReportStatus,
    ReportSummary,
    calculate_completeness,
    calculate_deviation,
    summarize,
)


class NotFound(Exception):
    pass


class UnknownCategory(Exception):
    def __init__(self, participant_index: int):
        super().__init__("Неизвестная категория участника")
        self.participant_index = participant_index


class IncompleteReport(Exception):
    pass


class ReportAlreadyApproved(Exception):
    pass


ProjectValue = str | int | date | None


@dataclass(frozen=True)
class ProjectChange:
    field_name: str
    old_value: ProjectValue
    new_value: ProjectValue
    timestamp: datetime


@dataclass(frozen=True)
class EventListing:
    id: int
    title: str
    date: date
    location: str | None
    description: str | None
    participant_count: int


@dataclass(frozen=True)
class ReportDraft:
    project_id: int
    period_start: date
    period_end: date
    summary: ReportSummary
    completeness_pct: int


@dataclass(frozen=True)
class ReportSnapshot(ReportDraft):
    id: int
    status: ReportStatus


@dataclass(frozen=True)
class ReportState:
    status: ReportStatus
    completeness_pct: int


class ProjectRepository(Protocol):
    def create_project(self, card: ProjectCard) -> int: ...
    def project_exists(self, project_id: int) -> bool: ...
    def get_project(self, project_id: int) -> ProjectCard | None: ...
    def lock_project(self, project_id: int) -> ProjectCard | None: ...
    def update_project(
        self, project_id: int, card: ProjectCard, changes: list[ProjectChange],
    ) -> None: ...


class EventRepository(Protocol):
    def create_event(self, project_id: int, event: EventDetails) -> tuple[int, int]: ...
    def list_events(self, project_id: int) -> list[EventListing]: ...
    def event_belongs_to_project(self, project_id: int, event_id: int) -> bool: ...
    def create_indicator(self, indicator: IndicatorDetails) -> int: ...


class ReportRepository(Protocol):
    def report_source(
        self, project_id: int, start: date, end: date,
    ) -> tuple[list[ReportEvent], list[ReportIndicator]]: ...
    def create_report(self, draft: ReportDraft) -> ReportSnapshot: ...
    def get_report(self, report_id: int) -> ReportSnapshot | None: ...
    def lock_report(self, report_id: int) -> ReportState | None: ...
    def approve_report(self, report_id: int) -> None: ...


@dataclass(frozen=True)
class Repositories:
    projects: ProjectRepository
    events: EventRepository
    reports: ReportRepository


class Transaction(Protocol):
    def __call__(
        self, *, consistent_snapshot: bool = False,
    ) -> AbstractContextManager[Repositories]: ...


class Accounting(Protocol):
    def create_project(self, card: ProjectCard) -> int: ...
    def get_project(self, project_id: int) -> ProjectCard: ...
    def update_project(self, project_id: int, card: ProjectCard) -> None: ...
    def create_event(self, project_id: int, event: EventDetails) -> tuple[int, int]: ...
    def list_events(self, project_id: int) -> list[EventListing]: ...
    def create_indicator(
        self, project_id: int, indicator: IndicatorDetails,
    ) -> tuple[int, Decimal | None, str | None]: ...
    def create_report(self, project_id: int, start: date, end: date) -> ReportSnapshot: ...
    def get_report(self, report_id: int) -> ReportSnapshot: ...
    def submit_report(self, report_id: int) -> ReportState: ...


class AccountingService:
    def __init__(
        self,
        transaction: Transaction,
        participant_categories: frozenset[str],
    ):
        self.transaction = transaction
        self.participant_categories = participant_categories

    def create_project(self, card: ProjectCard) -> int:
        with self.transaction() as repositories:
            return repositories.projects.create_project(card)

    def get_project(self, project_id: int) -> ProjectCard:
        with self.transaction() as repositories:
            card = repositories.projects.get_project(project_id)
            if card is None:
                raise NotFound("Проект не найден")
            return card

    def update_project(self, project_id: int, card: ProjectCard) -> None:
        with self.transaction() as repositories:
            previous = repositories.projects.lock_project(project_id)
            if previous is None:
                raise NotFound("Проект не найден")

            timestamp = datetime.now(timezone.utc)
            changes = []
            for field in fields(card):
                old = getattr(previous, field.name)
                new = getattr(card, field.name)
                if old != new:
                    changes.append(ProjectChange(field.name, old, new, timestamp))
            if changes:
                repositories.projects.update_project(project_id, card, changes)

    def create_event(self, project_id: int, event: EventDetails) -> tuple[int, int]:
        for index, participant in enumerate(event.participants):
            if participant.category not in self.participant_categories:
                raise UnknownCategory(index)
        with self.transaction() as repositories:
            if not repositories.projects.project_exists(project_id):
                raise NotFound("Проект не найден")
            return repositories.events.create_event(project_id, event)

    def list_events(self, project_id: int) -> list[EventListing]:
        with self.transaction(consistent_snapshot=True) as repositories:
            if not repositories.projects.project_exists(project_id):
                raise NotFound("Проект не найден")
            return repositories.events.list_events(project_id)

    def create_indicator(
        self, project_id: int, indicator: IndicatorDetails,
    ) -> tuple[int, Decimal | None, str | None]:
        with self.transaction() as repositories:
            if not repositories.events.event_belongs_to_project(project_id, indicator.event_id):
                raise NotFound("Мероприятие проекта не найдено")
            deviation, warning = calculate_deviation(indicator.value, indicator.target_value)
            return repositories.events.create_indicator(indicator), deviation, warning

    def create_report(self, project_id: int, start: date, end: date) -> ReportSnapshot:
        with self.transaction(consistent_snapshot=True) as repositories:
            project = repositories.projects.get_project(project_id)
            if project is None:
                raise NotFound("Проект не найден")
            events, indicators = repositories.reports.report_source(project_id, start, end)
            draft = ReportDraft(
                project_id, start, end, summarize(indicators),
                calculate_completeness(project, events, indicators),
            )
            return repositories.reports.create_report(draft)

    def get_report(self, report_id: int) -> ReportSnapshot:
        with self.transaction() as repositories:
            report = repositories.reports.get_report(report_id)
            if report is None:
                raise NotFound("Отчёт не найден")
            return report

    def submit_report(self, report_id: int) -> ReportState:
        with self.transaction() as repositories:
            report = repositories.reports.lock_report(report_id)
            if report is None:
                raise NotFound("Отчёт не найден")
            if report.status == APPROVED:
                raise ReportAlreadyApproved("Отчёт уже утверждён")
            if report.completeness_pct < APPROVAL_THRESHOLD:
                raise IncompleteReport("Для утверждения отчёта нужна полнота не менее 90%")
            repositories.reports.approve_report(report_id)
            return ReportState(APPROVED, report.completeness_pct)
