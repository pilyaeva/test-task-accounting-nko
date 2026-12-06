from dataclasses import dataclass
from datetime import date
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from typing import Literal, TypedDict


IndicatorType = Literal["количественный", "качественный"]
ReportStatus = Literal["черновик", "утверждён"]
DRAFT = "черновик"
APPROVED = "утверждён"
APPROVAL_THRESHOLD = 90


@dataclass(frozen=True)
class ProjectCard:
    name: str
    fpg_grant_id: str
    start_date: date
    end_date: date
    org_size: int
    description: str | None


@dataclass(frozen=True)
class Participant:
    pseudonym: str
    category: str


@dataclass(frozen=True)
class Attachment:
    file_name: str
    material_type: str
    url: str


@dataclass(frozen=True)
class EventDetails:
    title: str
    date: date
    location: str | None
    description: str | None
    participants: list[Participant]
    attachments: list[Attachment]


@dataclass(frozen=True)
class ReportEvent:
    id: int
    title: str
    date: date
    description: str | None
    has_participants: bool
    has_attachments: bool


@dataclass(frozen=True)
class IndicatorDetails:
    name: str
    indicator_type: IndicatorType
    value: Decimal
    target_value: Decimal | None
    unit: str
    period: str
    event_id: int


@dataclass(frozen=True)
class ReportIndicator:
    id: int
    details: IndicatorDetails


class ReportSummary(TypedDict):
    indicators_total: int
    indicators_with_target: int
    warnings: list[str]


def calculate_deviation(
    value: Decimal, target_value: Decimal | None,
) -> tuple[Decimal | None, str | None]:
    if target_value is None:
        return None, "Целевое значение не задано"
    if target_value == 0:
        return None, "Целевое значение равно нулю"

    ratio = (Fraction(value) - Fraction(target_value)) * 100 / Fraction(target_value)
    with localcontext(Context(prec=28)):
        deviation = Decimal(ratio.numerator) / Decimal(ratio.denominator)

    if abs(ratio) <= 30:
        return deviation, None
    direction = "выше" if value > target_value else "ниже"
    return deviation, f"Фактическое значение {direction} целевого более чем на 30%"


def summarize(indicators: list[ReportIndicator]) -> ReportSummary:
    warnings = []
    for indicator in sorted(indicators, key=lambda item: item.id):
        _, warning = calculate_deviation(indicator.details.value, indicator.details.target_value)
        if warning is not None:
            warnings.append(warning)
    return {
        "indicators_total": len(indicators),
        "indicators_with_target": sum(i.details.target_value is not None for i in indicators),
        "warnings": warnings,
    }


def calculate_completeness(
    project: ProjectCard, events: list[ReportEvent], indicators: list[ReportIndicator],
) -> int:
    if not events or not indicators:
        return 0

    passed = sum((
        bool(project.name.strip()), bool(project.fpg_grant_id.strip()),
        project.start_date is not None, project.end_date is not None,
    ))
    event_ids = {event.id for event in events}
    for event in events:
        passed += sum((
            bool(event.title.strip()), event.date is not None,
            bool(event.description and event.description.strip()),
            event.has_participants, event.has_attachments,
        ))
    for indicator in indicators:
        data = indicator.details
        passed += sum((
            bool(data.name.strip()), bool(data.indicator_type.strip()),
            data.value is not None, bool(data.unit.strip()), data.event_id in event_ids,
        ))

    total = 4 + 5 * (len(events) + len(indicators))
    return (200 * passed + total) // (2 * total)
