import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field,
    StringConstraints, WithJsonSchema, model_validator,
)

from delonko.domain import IndicatorType


def validate_text(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Недопустимый нулевой символ")
    value.encode("utf-8")
    return value


def validate_nonblank(value: str) -> str:
    if not value.strip():
        raise ValueError("Строка не должна быть пустой")
    return value


def validate_date_format(value: object) -> object:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Ожидается дата в формате YYYY-MM-DD")
    return value


def validate_number(value: object) -> Decimal:
    if type(value) not in (int, Decimal):
        raise ValueError("Ожидается число")
    number = Decimal(value)
    if number.is_finite() and (number.adjusted() > 131_071 or number.as_tuple().exponent < -16_383):
        raise ValueError("Число выходит за пределы PostgreSQL NUMERIC")
    return number


def parse_path_id(value: str) -> int:
    if not re.fullmatch(r"\+?[0-9]+", value):
        raise ValueError("Ожидается целочисленный идентификатор")
    return int(value)


DatabaseText = Annotated[str, AfterValidator(validate_text)]
NonblankText = Annotated[DatabaseText, AfterValidator(validate_nonblank)]
CalendarDate = Annotated[date, BeforeValidator(validate_date_format)]
ResourceId = Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
GrantId = Annotated[str, StringConstraints(pattern=r"^ФПГ-[0-9]{4}-[0-9]+$")]
Pseudonym = Annotated[str, StringConstraints(pattern=r"^P-[0-9a-fA-F]{8}$")]
Number = Annotated[
    Decimal, Field(allow_inf_nan=False), BeforeValidator(validate_number),
    WithJsonSchema({"type": "number"}),
]
ResponseNumber = Annotated[Decimal, WithJsonSchema({"type": "number"})]


class ProjectCardFields(BaseModel):
    name: NonblankText
    fpg_grant_id: GrantId
    org_size: Annotated[int, Field(strict=True, ge=1, le=50)]
    description: DatabaseText | None = None


class ProjectInput(ProjectCardFields):
    start_date: CalendarDate
    end_date: CalendarDate

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("Дата окончания должна совпадать с датой начала или быть позже")
        return self


class ProjectCreated(BaseModel):
    id: int


class ProjectOutput(BaseModel):
    id: int
    name: str
    fpg_grant_id: str
    start_date: date
    end_date: date
    org_size: int
    description: str | None


class ParticipantInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pseudonym: Pseudonym
    category: DatabaseText


class AttachmentInput(BaseModel):
    file_name: NonblankText
    material_type: NonblankText
    url: NonblankText


class EventInput(BaseModel):
    title: NonblankText
    date: CalendarDate
    location: DatabaseText | None = None
    description: DatabaseText | None = None
    participants: list[ParticipantInput] = Field(default_factory=list)
    attachments: list[AttachmentInput] = Field(default_factory=list)


class EventCreated(BaseModel):
    id: int
    participant_count: int


class EventOutput(EventCreated):
    model_config = ConfigDict(from_attributes=True)

    title: str
    date: date
    location: str | None
    description: str | None


class IndicatorInput(BaseModel):
    name: NonblankText
    indicator_type: IndicatorType
    value: Number
    target_value: Number | None = None
    unit: NonblankText
    period: NonblankText
    event_id: ResourceId

    @model_validator(mode="after")
    def check_qualitative_value(self):
        if self.indicator_type == "качественный" and not 1 <= self.value <= 5:
            raise ValueError("Значение качественного показателя должно быть от 1 до 5")
        return self


class IndicatorCreated(BaseModel):
    id: str
    name: str
    indicator_type: IndicatorType
    value: ResponseNumber
    target_value: ResponseNumber | None
    unit: str
    period: str
    deviation_pct: ResponseNumber | None
    warning: str | None


class ReportInput(BaseModel):
    project_id: ResourceId
    period_start: CalendarDate
    period_end: CalendarDate

    @model_validator(mode="after")
    def check_period(self):
        if self.period_end < self.period_start:
            raise ValueError("Конец периода должен совпадать с началом или быть позже")
        return self


class SummaryOutput(BaseModel):
    indicators_total: int
    indicators_with_target: int
    warnings: list[str]


class ReportFields(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    summary: SummaryOutput
    completeness_pct: Annotated[int, Field(ge=0, le=100)]


class ReportCreated(ReportFields):
    status: Literal["черновик"]


class ReportOutput(ReportFields):
    project_id: int
    period_start: date
    period_end: date
    status: Literal["черновик", "утверждён"]


class ErrorOutput(BaseModel):
    detail: str


class ValidationIssue(BaseModel):
    loc: list[str | int]
    msg: str
    type: str


class ValidationErrorOutput(BaseModel):
    detail: list[ValidationIssue]
