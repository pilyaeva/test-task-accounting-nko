import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from threading import Barrier
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.sql.dml import Insert, Update

from delonko.application.event_service import EventService
from delonko.application.project_service import ProjectService
from delonko.domain import Attachment, EventDetails, Participant, ProjectCard
from delonko.infrastructure.config import database_url, participant_categories
from delonko.infrastructure.repository import Database
from delonko.infrastructure.schema import (
    event_attachments, event_participants, events, indicators,
    project_change_history, projects, reports,
)


API_URL = os.getenv("TEST_API_URL")
pytestmark = pytest.mark.skipif(not API_URL, reason="TEST_API_URL requires a running API with PostgreSQL")
PROJECT = {
    "name": "Проект", "fpg_grant_id": "ФПГ-2026-1234", "org_size": 5,
    "start_date": "2026-09-10", "end_date": "2026-09-20",
}
PERSON = {"pseudonym": "P-2F91A0B4", "category": "волонтёр"}
ATTACHMENT = {"file_name": "photo.png", "material_type": "фото", "url": "https://example.org/photo.png"}
COMPLETE_EVENT = {
    "title": "Встреча", "date": "2026-09-10", "description": "Сделали отчёт",
    "participants": [PERSON], "attachments": [ATTACHMENT],
}
INDICATOR = {"name": "Количество", "indicator_type": "количественный", "value": 0, "unit": "шт", "period": "год"}
MISSING_ID = 2_147_483_647


def request(method, path, body=None):
    if isinstance(body, str):
        data = body.encode("utf-8")
    else:
        data = None if body is None else json.dumps(body).encode("utf-8")
    call = Request(
        f"{API_URL}/api/v1{path}", data=data, method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        response = urlopen(call, timeout=10)
    except HTTPError as error:
        response = error
    with response:
        content = response.read()
        return response.status, json.loads(content, parse_float=Decimal) if content else None


def post(path, body=None, expected=201):
    code, result = request("POST", path, body)
    assert code == expected, result
    return result


@pytest.fixture
def project_id():
    return post("/projects", PROJECT)["id"]


@pytest.fixture(scope="module")
def engine():
    engine = create_engine(database_url())
    yield engine
    engine.dispose()


def records(engine, query):
    with engine.connect() as connection:
        return connection.execute(query).mappings().all()


def test_create_project_persists_card(engine):
    result = post("/projects", {**PROJECT, "end_date": PROJECT["start_date"], "org_size": 1})
    assert result == {"id": result["id"]}
    row, = records(engine, select(projects).where(projects.c.id == result["id"]))
    assert row["name"] == PROJECT["name"]
    assert row["description"] is None
    assert row["start_date"] == row["end_date"] == date(2026, 9, 10)
    assert isinstance(post("/projects", {**PROJECT, "org_size": 50, "description": ""})["id"], int)


@pytest.mark.parametrize("changes", [
    {"name": " \t"}, {"fpg_grant_id": "ФПГ-26-1"}, {"fpg_grant_id": "ФПГ-2026-1234\n"},
    {"org_size": 0}, {"org_size": 51}, {"org_size": True}, {"org_size": 5.0},
    {"end_date": "2026-09-09"}, {"start_date": "2026-9-10"}, {"start_date": 0},
])
def test_project_validation(changes):
    post("/projects", {**PROJECT, **changes}, expected=422)


def test_missing_project_field():
    post("/projects", {key: value for key, value in PROJECT.items() if key != "name"}, expected=422)


def test_event_persists_duplicates_and_metadata(project_id, engine):
    path = f"/projects/{project_id}/events"
    created = post(path, {**COMPLETE_EVENT, "date": "2026-08-31", "participants": [PERSON, PERSON]})
    assert created["participant_count"] == 2
    event_id = created["id"]
    participants = records(engine, select(event_participants).where(event_participants.c.event_id == event_id))
    assert [(p["pseudonym"], p["category"]) for p in participants] == [(PERSON["pseudonym"], PERSON["category"])] * 2
    attachment, = records(engine, select(event_attachments).where(event_attachments.c.event_id == event_id))
    assert {field: attachment[field] for field in ATTACHMENT} == ATTACHMENT
    assert post(path, {"title": "Планирование", "date": "2026-10-01"})["participant_count"] == 0


def test_list_events_filters_orders_and_counts_participants(project_id):
    path = f"/projects/{project_id}/events"
    assert request("GET", path) == (200, [])
    other_project = post("/projects", PROJECT)["id"]
    post(f"/projects/{other_project}/events", COMPLETE_EVENT)
    later = {"title": "Поздняя встреча", "date": "2026-09-11"}
    later_id = post(path, later)["id"]
    earlier = {
        "title": "Ранняя встреча", "date": "2026-09-10",
        "location": "Центр", "description": "Обсуждение",
    }
    earlier_id = post(path, {**earlier, "participants": [PERSON, PERSON]})["id"]
    same_day = {"title": "Следующая встреча", "date": earlier["date"]}
    same_day_id = post(path, same_day)["id"]
    assert request("GET", path) == (200, [
        {"id": earlier_id, **earlier, "participant_count": 2},
        {"id": same_day_id, **same_day, "location": None, "description": None, "participant_count": 0},
        {"id": later_id, **later, "location": None, "description": None, "participant_count": 0},
    ])


@pytest.mark.parametrize("changes", [
    {"title": "  "}, {"date": None}, {"date": "2026-02-29"},
    {"participants": [{**PERSON, "pseudonym": "Иван Иванов"}]},
    {"participants": [PERSON, {**PERSON, "category": "Иван Иванов"}]},
    {"participants": [{**PERSON, "full_name": "Иван Иванов"}]},
    {"attachments": [{**ATTACHMENT, "url": " "}]},
])
def test_invalid_event_does_not_write(project_id, engine, changes):
    result = post(f"/projects/{project_id}/events", {**COMPLETE_EVENT, **changes}, expected=422)
    assert "Иван Иванов" not in repr(result)
    assert records(engine, select(events).where(events.c.project_id == project_id)) == []


def test_project_update_history(project_id, engine):
    path = f"/projects/{project_id}"
    first = {**PROJECT, "name": "Новое название", "description": "Описание"}
    assert request("GET", path) == (200, {"id": project_id, **PROJECT, "description": None})
    assert request("PUT", path, first) == (204, None)
    assert request("GET", path) == (200, {"id": project_id, **first})
    second = {**first, "org_size": 50, "end_date": "2026-09-29"}
    second.pop("description")
    assert request("PUT", path, second) == (204, None)
    assert request("PUT", path, second) == (204, None)
    assert request("GET", path) == (200, {"id": project_id, **second, "description": None})
    changes = records(engine, select(project_change_history).where(
        project_change_history.c.project_id == project_id,
    ).order_by(project_change_history.c.id))
    assert [(c["field_name"], c["old_value"], c["new_value"]) for c in changes] == [
        ("name", "Проект", "Новое название"), ("description", None, "Описание"),
        ("end_date", "2026-09-20", "2026-09-29"), ("org_size", 5, 50),
        ("description", "Описание", None),
    ]
    assert all(c["timestamp"].utcoffset() == timedelta(0) for c in changes)
    assert request("PUT", path, {**PROJECT, "org_size": 0})[0] == 422


@pytest.mark.parametrize(("statement", "table", "operation"), [
    (Insert, event_participants, "event"), (Insert, event_attachments, "event"),
    (Insert, project_change_history, "update"), (Update, projects, "update"),
])
def test_failed_related_write_rolls_back(project_id, engine, statement, table, operation):
    def fail_write(connection, clause, multiparams, params, execution_options):
        if isinstance(clause, statement) and clause.table.name == table.name:
            raise RuntimeError("Искусственная ошибка записи")

    transaction = Database(engine).transaction
    event.listen(engine, "before_execute", fail_write)
    try:
        with pytest.raises(RuntimeError, match="Искусственная ошибка записи"):
            if operation == "event":
                EventService(transaction, participant_categories()).create_event(project_id, EventDetails(
                    "Встреча", date(2026, 9, 10), None, "Описание",
                    [Participant(**PERSON)], [Attachment(**ATTACHMENT)],
                ))
            else:
                ProjectService(transaction).update_project(project_id, ProjectCard(
                    "Новое название", PROJECT["fpg_grant_id"], date(2026, 9, 10),
                    date(2026, 9, 20), 5, None,
                ))
    finally:
        event.remove(engine, "before_execute", fail_write)

    assert records(engine, select(events).where(events.c.project_id == project_id)) == []
    history = select(project_change_history).where(project_change_history.c.project_id == project_id)
    assert records(engine, history) == []
    project, = records(engine, select(projects).where(projects.c.id == project_id))
    assert project["name"] == "Проект"


def test_indicator_validation_and_response(project_id, engine):
    event_id = post(f"/projects/{project_id}/events", COMPLETE_EVENT)["id"]
    path = f"/projects/{project_id}/indicators"
    body = {**INDICATOR, "event_id": event_id}
    result = post(path, {**body, "value": 5, "target_value": 10})
    assert result["id"].startswith("ind_")
    assert result == {
        "id": result["id"], **INDICATOR, "value": 5, "target_value": 10, "deviation_pct": -50,
        "warning": "Фактическое значение ниже целевого более чем на 30%",
    }
    assert post(path, {**body, "value": 13, "target_value": 10})["warning"] is None
    precise = json.dumps({**body, "value": "PRECISE", "target_value": 1}).replace(
        '"PRECISE"', "1.300000000000000001",
    )
    assert post(path, precise)["warning"] == "Фактическое значение выше целевого более чем на 30%"
    for target, warning in [
        (None, "Целевое значение не задано"), (0, "Целевое значение равно нулю"),
    ]:
        response = post(path, {**body, "target_value": target})
        assert response["warning"] == warning
        assert response["deviation_pct"] is None

    for boundary in (1, 5):
        post(path, {**body, "indicator_type": "качественный", "value": boundary})

    before = records(engine, select(indicators).where(indicators.c.event_id == event_id))
    post(path, {**body, "indicator_type": "качественный", "value": 0}, expected=422)
    post(path, {**body, "value": "5"}, expected=422)
    post(path, {**body, "target_value": float("inf")}, expected=422)
    post(path, {**body, "event_id": "1"}, expected=422)
    post(path, {**body, "event_id": MISSING_ID}, expected=404)
    post(f"/projects/{MISSING_ID}/indicators", body, expected=404)
    other_project = post("/projects", PROJECT)["id"]
    post(f"/projects/{other_project}/indicators", body, expected=404)
    assert records(engine, select(indicators).where(indicators.c.event_id == event_id)) == before


def test_report_period_and_snapshot(project_id, engine):
    other = post("/projects", PROJECT)["id"]
    for owner, day, target in [
        (project_id, "2026-09-09", None), (project_id, "2026-09-10", 0),
        (project_id, "2026-09-20", None), (project_id, "2026-09-21", 10),
        (other, "2026-09-10", 100),
    ]:
        event_id = post(f"/projects/{owner}/events", {**COMPLETE_EVENT, "date": day})["id"]
        post(f"/projects/{owner}/indicators", {**INDICATOR, "event_id": event_id, "target_value": target})

    period = {"project_id": project_id, "period_start": "2026-09-10", "period_end": "2026-09-20"}
    report = post("/reports", period)
    assert report == {
        "id": report["id"], "status": "черновик", "completeness_pct": 100,
        "summary": {
            "indicators_total": 2, "indicators_with_target": 1,
            "warnings": ["Целевое значение равно нулю", "Целевое значение не задано"],
        },
    }

    report_path = f"/reports/{report['id']}"
    assert request("GET", report_path) == (200, {**period, **report})
    post(f"/projects/{project_id}/events", {"title": "Новая встреча", "date": "2026-09-11"})
    newer = post("/reports", period)
    assert newer["completeness_pct"] == 90
    assert request("GET", report_path) == (200, {**period, **report})
    assert post(f"{report_path}/submit", expected=204) is None
    assert request("GET", report_path) == (200, {**period, **report, "status": "утверждён"})
    row, = records(engine, select(reports).where(reports.c.id == report["id"]))
    assert {field: row[field] for field in report["summary"]} == report["summary"]
    assert row["status"] == "утверждён"
    post(f"{report_path}/submit", expected=409)
    assert post(f"/reports/{newer['id']}/submit", expected=204) is None
    assert request("GET", f"/reports/{newer['id']}") == (
        200, {**period, **newer, "status": "утверждён"},
    )

    empty = post("/reports", {**period, "period_start": "2026-09-22", "period_end": "2026-09-22"})
    assert empty["completeness_pct"] == 0
    assert empty["summary"] == {"indicators_total": 0, "indicators_with_target": 0, "warnings": []}
    post(f"/reports/{empty['id']}/submit", expected=400)
    row, = records(engine, select(reports).where(reports.c.id == empty["id"]))
    assert row["status"] == "черновик"


def test_concurrent_submit(project_id):
    day = COMPLETE_EVENT["date"]
    event_id = post(f"/projects/{project_id}/events", COMPLETE_EVENT)["id"]
    post(f"/projects/{project_id}/indicators", {**INDICATOR, "event_id": event_id})
    report = post("/reports", {"project_id": project_id, "period_start": day, "period_end": day})
    barrier = Barrier(2)

    def submit():
        barrier.wait(timeout=10)
        return request("POST", f"/reports/{report['id']}/submit")[0]

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(submit) for _ in range(2)]
        assert sorted(future.result() for future in futures) == [204, 409]


def test_submit_rejects_saved_low_completeness_after_source_improves(project_id, engine):
    day = COMPLETE_EVENT["date"]
    events_path = f"/projects/{project_id}/events"
    event_id = post(events_path, COMPLETE_EVENT)["id"]
    incomplete_event_id = post(events_path, {
        **COMPLETE_EVENT, "participants": [], "attachments": [],
    })["id"]
    post(f"/projects/{project_id}/indicators", {**INDICATOR, "event_id": event_id})
    period = {"project_id": project_id, "period_start": day, "period_end": day}
    report = post("/reports", period)
    assert report["completeness_pct"] == 89
    with engine.begin() as connection:
        connection.execute(
            event_participants.insert().values(event_id=incomplete_event_id, **PERSON),
        )
        connection.execute(
            event_attachments.insert().values(event_id=incomplete_event_id, **ATTACHMENT),
        )
    assert post("/reports", period)["completeness_pct"] == 100

    path = f"/reports/{report['id']}"
    saved = {**period, **report}
    assert request("GET", path) == (200, saved)
    post(f"{path}/submit", expected=400)
    assert request("GET", path) == (200, saved)


def test_missing_resources():
    post(f"/projects/{MISSING_ID}/events", COMPLETE_EVENT, expected=404)
    assert request("PUT", f"/projects/{MISSING_ID}", PROJECT)[0] == 404
    post("/reports", {
        "project_id": MISSING_ID, "period_start": "2026-09-01", "period_end": "2026-09-30",
    }, expected=404)
    post(f"/reports/{MISSING_ID}/submit", expected=404)
    for path in (f"/projects/{MISSING_ID}", f"/projects/{MISSING_ID}/events", f"/reports/{MISSING_ID}"):
        code, error = request("GET", path)
        assert code == 404
        assert isinstance(error["detail"], str)


@pytest.mark.parametrize("invalid", [0, -1, "abc", "1.0", "1e0", 2_147_483_648])
def test_invalid_path_ids(invalid):
    post(f"/projects/{invalid}/events", COMPLETE_EVENT, expected=422)
    assert request("PUT", f"/projects/{invalid}", PROJECT)[0] == 422
    post(f"/reports/{invalid}/submit", expected=422)
    for path in (f"/projects/{invalid}", f"/projects/{invalid}/events", f"/reports/{invalid}"):
        code, error = request("GET", path)
        assert code == 422
        issue, = error["detail"]
        assert issue["loc"][0] == "path"
        assert set(issue) == {"loc", "msg", "type"}


def test_invalid_report_period_and_body_ids(project_id):
    period = {"project_id": project_id, "period_start": "2026-09-20", "period_end": "2026-09-10"}
    post("/reports", period, expected=422)
    for invalid in [True, 0, str(project_id), 2_147_483_648]:
        post("/reports", {**period, "period_end": period["period_start"], "project_id": invalid}, expected=422)
