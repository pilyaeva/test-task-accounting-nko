# Схема данных мероприятий

## Диаграмма

```mermaid
erDiagram
    projects ||..o{ events : "project_id"
    events ||..o{ event_participants : "event_id"
    events ||..o{ event_attachments : "event_id"
    events ||..o{ indicators : "event_id"

    projects {
        INTEGER id PK
    }
    events {
        INTEGER id PK
        INTEGER project_id FK
        TEXT title
        DATE date
        TEXT location
        TEXT description
    }
    event_participants {
        INTEGER id PK
        INTEGER event_id FK
        TEXT pseudonym
        TEXT category
    }
    event_attachments {
        INTEGER id PK
        INTEGER event_id FK
        TEXT file_name
        TEXT material_type
        TEXT url
    }
    indicators {
        INTEGER id PK
        INTEGER event_id FK
        TEXT name
        TEXT indicator_type
        NUMERIC value
        NUMERIC target_value
        TEXT unit
        TEXT period
    }

    style events,event_participants,event_attachments,indicators fill:#fef3c7,stroke:#a16207,color:#422006
    style projects fill:#e2e8f0,stroke:#64748b,color:#1e293b
```


## Таблицы

### `events` — мероприятия

| Поле | Тип данных | Ключ | NULLABLE | Описание |
|---|---|---|---|---|
| `id` | INTEGER | PK | Нет | Идентификатор мероприятия |
| `project_id` | INTEGER | FK → `projects.id` | Нет | Идентификатор проекта |
| `title` | TEXT | | Нет | Название мероприятия |
| `date` | DATE | | Нет | Дата мероприятия для отбора в отчёт |
| `location` | TEXT | | Да | Место проведения |
| `description` | TEXT | | Да | Описание мероприятия |

### `event_participants` — участники мероприятия

| Поле | Тип данных | Ключ | NULLABLE | Описание |
|---|---|---|---|---|
| `id` | INTEGER | PK | Нет | Идентификатор записи об участнике |
| `event_id` | INTEGER | FK → `events.id` | Нет | Идентификатор мероприятия |
| `pseudonym` | TEXT | | Нет | Псевдоним в формате `P-[0-9a-fA-F]{8}` |
| `category` | TEXT | | Нет | Категория участника из справочника |

### `event_attachments` — подтверждения мероприятия

| Поле | Тип данных | Ключ | NULLABLE | Описание |
|---|---|---|---|---|
| `id` | INTEGER | PK | Нет | Идентификатор подтверждения |
| `event_id` | INTEGER | FK → `events.id` | Нет | Идентификатор мероприятия |
| `file_name` | TEXT | | Нет | Имя файла |
| `material_type` | TEXT | | Нет | Тип подтверждающего материала |
| `url` | TEXT | | Нет | Ссылка на файл |

### `indicators` — показатели мероприятия

| Поле | Тип данных | Ключ | NULLABLE | Описание |
|---|---|---|---|---|
| `id` | INTEGER | PK | Нет | Внутренний идентификатор показателя |
| `event_id` | INTEGER | FK → `events.id` | Нет | Идентификатор мероприятия |
| `name` | TEXT | | Нет | Название показателя |
| `indicator_type` | TEXT | | Нет | Тип показателя |
| `value` | NUMERIC | | Нет | Фактическое значение |
| `target_value` | NUMERIC | | Да | Целевое значение |
| `unit` | TEXT | | Нет | Единица измерения |
| `period` | TEXT | | Нет | Текстовое обозначение периода |
