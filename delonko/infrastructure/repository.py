from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import Engine

from delonko.application.repositories import Repositories
from delonko.infrastructure.event_repository import SqlEventRepository
from delonko.infrastructure.project_repository import SqlProjectRepository
from delonko.infrastructure.report_repository import SqlReportRepository


class Database:
    def __init__(self, engine: Engine):
        self.engine = engine

    @contextmanager
    def transaction(self, *, consistent_snapshot: bool = False) -> Iterator[Repositories]:
        with self.engine.connect() as connection:
            if consistent_snapshot:
                connection = connection.execution_options(isolation_level="REPEATABLE READ")
            with connection.begin():
                yield Repositories(
                    projects=SqlProjectRepository(connection),
                    events=SqlEventRepository(connection),
                    reports=SqlReportRepository(connection),
                )
