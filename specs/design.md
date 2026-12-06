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

### Общая диаграмма с PK и FK (без деталей)

```mermaid
erDiagram
    projects ||..o{ events : "project_id"
    projects ||..o{ project_change_history : "project_id"
    projects ||..o{ reports : "project_id"
    events ||..o{ event_participants : "event_id"
    events ||..o{ event_attachments : "event_id"
    events ||..o{ indicators : "event_id"

    projects {
        INTEGER id PK
    }
    events {
        INTEGER id PK
        INTEGER project_id FK
    }
    event_participants {
        INTEGER id PK
        INTEGER event_id FK
    }
    event_attachments {
        INTEGER id PK
        INTEGER event_id FK
    }
    project_change_history {
        INTEGER id PK
        INTEGER project_id FK
    }
    indicators {
        INTEGER id PK
        INTEGER event_id FK
    }
    reports {
        INTEGER id PK
        INTEGER project_id FK
    }
```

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

Ошибки API возвращаются в JSON-объекте с полем `detail`. Для `400`, `404` и `409` значение `detail` — текст ошибки. Для `422` это массив ошибок валидации. Каждая ошибка содержит путь к полю `loc`, текст `msg` и тип `type`.
