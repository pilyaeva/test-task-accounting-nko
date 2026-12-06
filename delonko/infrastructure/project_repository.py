from dataclasses import asdict, fields
from datetime import date

from sqlalchemy import Connection, insert, select, update

from delonko.application.repositories import ProjectChange, ProjectValue
from delonko.domain import ProjectCard
from delonko.infrastructure.schema import project_change_history, projects


project_columns = tuple(projects.c[field.name] for field in fields(ProjectCard))


def json_project_value(value: ProjectValue) -> str | int | None:
    return value.isoformat() if isinstance(value, date) else value


class SqlProjectRepository:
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
