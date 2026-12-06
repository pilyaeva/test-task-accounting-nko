from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

from delonko.domain import (
    EventDetails, IndicatorDetails, ProjectCard, ReportEvent, ReportIndicator,
    ReportStatus, ReportSummary,
)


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
