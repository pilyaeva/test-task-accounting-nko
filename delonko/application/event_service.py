from decimal import Decimal
from typing import Protocol

from delonko.application.errors import NotFound, UnknownCategory
from delonko.application.repositories import EventListing, Transaction
from delonko.domain import EventDetails, IndicatorDetails, calculate_deviation


class EventOperations(Protocol):
    def create_event(self, project_id: int, event: EventDetails) -> tuple[int, int]: ...
    def list_events(self, project_id: int) -> list[EventListing]: ...
    def create_indicator(
        self, project_id: int, indicator: IndicatorDetails,
    ) -> tuple[int, Decimal | None, str | None]: ...


class EventService:
    def __init__(self, transaction: Transaction, participant_categories: frozenset[str]):
        self.transaction = transaction
        self.participant_categories = participant_categories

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
