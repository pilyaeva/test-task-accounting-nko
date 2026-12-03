# Design

## Стек

- Python 3.11, 
- Pydantic,
- Pytest,
- FastAPI,
- PostgreSQL,
- SQLAlchemy,
- Alembic

## Архитектура

- `api` — контроллеры, DTO, обработчики ошибок
- `application` — сервисы, бизнес-сценарии
- `domain` — сущности, бизнес-правила
- `infrastructure` — репозитории, конфигурация

Отклонение, агрегация и полнота рассчитываются детерминированными функциями в `domain`. Расчёты и правила утверждения покрываются минимум пятью сценариями pytest без запуска HTTP-сервера.

## Модель данных

База данных присваивает целочисленный первичный ключ `id` при создании записи.

- [Схема проектов](features/projects/01-schema.md)
- [Схема мероприятий](features/events/01-schema.md)
- [Схема отчётов](features/reports/01-schema.md)

## API

- `POST /api/v1/projects` — [создание проекта](features/projects/02-creation.md)
- `PUT /api/v1/projects/{project_id}` — [редактирование проекта](features/projects/03-edition.md)
- `GET /api/v1/projects/{project_id}` — [чтение проекта](features/projects/04-reading.md)
- `POST /api/v1/projects/{project_id}/events` — [создание мероприятия](features/events/02-creation.md)
- `GET /api/v1/projects/{project_id}/events` — [просмотр списка мероприятий](features/events/03-reading.md)
- `POST /api/v1/projects/{project_id}/indicators` — [регистрация показателя](features/events/04-indicator-creation.md)
- `POST /api/v1/reports` — [создание отчёта](features/reports/02-creation.md)
- `GET /api/v1/reports/{report_id}` — [просмотр отчёта](features/reports/03-reading.md)
- `POST /api/v1/reports/{report_id}/submit` — [утверждение отчёта](features/reports/04-submission.md)
