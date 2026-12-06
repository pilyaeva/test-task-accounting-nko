from dataclasses import fields
from datetime import datetime, timezone
from typing import Protocol

from delonko.application.errors import NotFound
from delonko.application.repositories import ProjectChange, Transaction
from delonko.domain import ProjectCard


class ProjectOperations(Protocol):
    def create_project(self, card: ProjectCard) -> int: ...
    def get_project(self, project_id: int) -> ProjectCard: ...
    def update_project(self, project_id: int, card: ProjectCard) -> None: ...


class ProjectService:
    def __init__(self, transaction: Transaction):
        self.transaction = transaction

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
