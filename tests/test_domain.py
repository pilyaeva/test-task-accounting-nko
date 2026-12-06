from contextlib import contextmanager
from dataclasses import replace
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from delonko.application.errors import IncompleteReport, ReportAlreadyApproved
from delonko.application.report_service import ReportService
from delonko.application.repositories import ReportState
from delonko.domain import (
    APPROVED, DRAFT, IndicatorDetails, ProjectCard, ReportEvent, ReportIndicator,
    calculate_completeness, calculate_deviation, summarize,
)


DAY = date(2026, 9, 1)
PROJECT = ProjectCard("Проект", "ФПГ-2026-1", DAY, DAY, 1, None)
EVENT = ReportEvent(1, "Встреча", DAY, "Обсуждение", True, True)
INDICATOR = IndicatorDetails("Показатель", "количественный", Decimal(0), None, "шт", "месяц", 1)


@pytest.mark.parametrize(("actual", "target", "deviation", "warning"), [
    ("1.3", "1", 30, None),
    ("7", "10", -30, None),
    ("1.300000000000000000000000001", "1", Decimal("30.00000000000000000000000010"),
     "Фактическое значение выше целевого более чем на 30%"),
    ("5", "10", -50, "Фактическое значение ниже целевого более чем на 30%"),
    ("-20", "-10", 100, "Фактическое значение ниже целевого более чем на 30%"),
    ("5", None, None, "Целевое значение не задано"),
    ("5", "0", None, "Целевое значение равно нулю"),
])
def test_deviation(actual, target, deviation, warning):
    assert calculate_deviation(Decimal(actual), None if target is None else Decimal(target)) == (
        deviation, warning,
    )


@pytest.mark.parametrize(("events", "indicators", "expected"), [
    ([], [], 0),
    ([EVENT], [], 0),
    ([], [ReportIndicator(1, INDICATOR)], 0),
    ([EVENT], [ReportIndicator(1, INDICATOR)], 100),
    ([replace(EVENT, description=" \t", has_attachments=False)], [ReportIndicator(1, INDICATOR)], 86),
    ([replace(EVENT, description=" \t", has_attachments=False, has_participants=False)],
     [ReportIndicator(i, INDICATOR) for i in range(3)], 88),
    ([EVENT], [ReportIndicator(1, replace(INDICATOR, event_id=99))], 93),
])
def test_completeness(events, indicators, expected):
    assert calculate_completeness(PROJECT, events, indicators) == expected


def test_summary_counts_zero_target_and_preserves_id_order():
    assert summarize([
        ReportIndicator(9, replace(INDICATOR, target_value=Decimal(0))),
        ReportIndicator(2, INDICATOR),
        ReportIndicator(5, replace(INDICATOR, value=Decimal(7), target_value=Decimal(10))),
    ]) == {
        "indicators_total": 3,
        "indicators_with_target": 2,
        "warnings": ["Целевое значение не задано", "Целевое значение равно нулю"],
    }
    assert summarize([]) == {"indicators_total": 0, "indicators_with_target": 0, "warnings": []}


class ReportRepository:
    def __init__(self, completeness):
        self.report = ReportState(DRAFT, completeness)

    @contextmanager
    def transaction(self, *, consistent_snapshot=False):
        yield SimpleNamespace(reports=self)

    def lock_report(self, report_id):
        return self.report

    def approve_report(self, report_id):
        self.report = replace(self.report, status=APPROVED)


def test_submit_rejects_89_percent():
    repository = ReportRepository(89)
    service = ReportService(repository.transaction)
    with pytest.raises(IncompleteReport):
        service.submit_report(1)
    assert repository.report == ReportState(DRAFT, 89)


def test_submit_approves_90_percent():
    repository = ReportRepository(90)
    service = ReportService(repository.transaction)
    assert service.submit_report(1) == repository.report == ReportState(APPROVED, 90)


def test_duplicate_submit_conflicts():
    repository = ReportRepository(90)
    service = ReportService(repository.transaction)
    service.submit_report(1)
    with pytest.raises(ReportAlreadyApproved):
        service.submit_report(1)
