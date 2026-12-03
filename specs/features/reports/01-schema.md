# Схема данных отчётов

## Диаграмма

```mermaid
erDiagram
    projects ||..o{ reports : "project_id"

    projects {
        INTEGER id PK
    }
    reports {
        INTEGER id PK
        INTEGER project_id FK
        DATE period_start
        DATE period_end
        TEXT status
        INTEGER indicators_total
        INTEGER indicators_with_target
        TEXT[] warnings
        SMALLINT completeness_pct
    }

    style reports fill:#fef3c7,stroke:#a16207,color:#422006
    style projects fill:#e2e8f0,stroke:#64748b,color:#1e293b
```

## Таблицы

### `reports` — отчёты

| Поле | Тип данных | Ключ | NULLABLE | Описание |
|---|---|---|---|---|
| `id` | INTEGER | PK | Нет | Идентификатор отчёта |
| `project_id` | INTEGER | FK → `projects.id` | Нет | Идентификатор проекта |
| `period_start` | DATE | | Нет | Первый день отчётного периода, включительно |
| `period_end` | DATE | | Нет | Последний день отчётного периода, включительно |
| `status` | TEXT | | Нет | `черновик` при создании, `утверждён` после утверждения |
| `indicators_total` | INTEGER | | Нет | Общее колличество показателей |
| `indicators_with_target` | INTEGER | | Нет | Число показателей с заданной целью |
| `warnings` | TEXT[] | | Нет | Предупреждения по показателям |
| `completeness_pct` | SMALLINT | | Нет | Сохранённая полнота в целых процентах от 0 до 100 |
