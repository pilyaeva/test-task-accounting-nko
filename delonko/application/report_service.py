from datetime import date
from typing import Protocol

from delonko.application.errors import IncompleteReport, NotFound, ReportAlreadyApproved
from delonko.application.repositories import ReportDraft, ReportSnapshot, ReportState, Transaction
from delonko.domain import APPROVAL_THRESHOLD, APPROVED, calculate_completeness, summarize


class ReportOperations(Protocol):
    def create_report(self, project_id: int, start: date, end: date) -> ReportSnapshot: ...
    def get_report(self, report_id: int) -> ReportSnapshot: ...
    def submit_report(self, report_id: int) -> ReportState: ...


class ReportService:
    def __init__(self, transaction: Transaction):
        self.transaction = transaction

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
