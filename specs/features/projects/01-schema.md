# Схема данных проектов

## Диаграмма

```mermaid
erDiagram
    projects ||..o{ project_change_history : "project_id"

    projects {
        INTEGER id PK
        TEXT name
        TEXT fpg_grant_id
        DATE start_date
        DATE end_date
        INTEGER org_size
        TEXT description
    }
    project_change_history {
        INTEGER id PK
        INTEGER project_id FK
        TEXT field_name
        JSONB old_value
        JSONB new_value
        TIMESTAMPTZ timestamp
    }
```

## Таблицы

### `projects` — карточки проектов

| Поле           | Тип данных | Ключ | NULLABLE | Описание                |
| -------------- | ---------- | ---- | -------- | ----------------------- |
| `id`           | INTEGER    | PK   | Нет      | Идентификатор проекта   |
| `name`         | TEXT       |      | Нет      | Название проекта        |
| `fpg_grant_id` | TEXT       |      | Нет      | Идентификатор гранта    |
| `start_date`   | DATE       |      | Нет      | Дата начала проекта     |
| `end_date`     | DATE       |      | Нет      | Дата окончания проекта  |
| `org_size`     | INTEGER    |      | Нет      | Размер организации      |
| `description`  | TEXT       |      | Да       | Описание проекта        |

### `project_change_history` — журнал изменений проекта

| Поле         | Тип данных  | Ключ               | NULLABLE | Описание                              |
| ------------ | ----------- | ------------------ | -------- | ------------------------------------- |
| `id`         | INTEGER     | PK                 | Нет      | Идентификатор записи истории          |
| `project_id` | INTEGER     | FK → `projects.id` | Нет      | Проект, карточка которого изменилась  |
| `field_name` | TEXT        |                    | Нет      | Имя изменённого поля карточки         |
| `old_value`  | JSONB       |                    | Нет      | Значение поля до изменения            |
| `new_value`  | JSONB       |                    | Нет      | Значение поля после изменения         |
| `timestamp`  | TIMESTAMPTZ |                    | Нет      | Время изменения в UTC                 |

Даты в `old_value` и `new_value` хранятся строками `YYYY-MM-DD`, размер организации — числом, отсутствие описания — значением `null` внутри JSON.
