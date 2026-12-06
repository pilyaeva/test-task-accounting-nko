from dataclasses import asdict

from sqlalchemy import Connection, func, insert, select

from delonko.application.repositories import EventListing
from delonko.domain import EventDetails, IndicatorDetails
from delonko.infrastructure.schema import event_attachments, event_participants, events, indicators


class SqlEventRepository:
    def __init__(self, connection: Connection):
        self.connection = connection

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
