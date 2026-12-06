import json
from dataclasses import asdict
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response
from fastapi.routing import APIRoute
from pydantic import BeforeValidator

from delonko.api.schemas import (
    ErrorOutput, EventCreated, EventInput, EventOutput, IndicatorCreated, IndicatorInput,
    ProjectCreated, ProjectInput, ProjectOutput, ReportCreated, ReportInput, ReportOutput,
    ValidationErrorOutput, parse_path_id,
)
from delonko.application import Accounting
from delonko.domain import Attachment, EventDetails, IndicatorDetails, Participant, ProjectCard


class DecimalJSONRequest(Request):
    async def json(self):
        return json.loads(await self.body(), parse_float=Decimal, parse_constant=Decimal)


class DecimalJSONRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            return await handler(DecimalJSONRequest(request.scope, request.receive))

        return handle


class IndicatorJSONResponse(Response):
    media_type = "application/json"

    def render(self, content: IndicatorCreated) -> bytes:
        # Decimal values are valid JSON numbers when emitted without quotes.
        fields = []
        for key, value in content.model_dump().items():
            encoded = str(value) if isinstance(value, Decimal) else json.dumps(value, ensure_ascii=False)
            fields.append(f"{json.dumps(key)}:{encoded}")
        return ("{" + ",".join(fields) + "}").encode("utf-8")


router = APIRouter(prefix="/api/v1", responses={
    422: {"model": ValidationErrorOutput, "description": "Ошибка валидации"},
})
indicator_router = APIRouter(route_class=DecimalJSONRoute)
PathId = Annotated[int, BeforeValidator(parse_path_id), Path(ge=1, le=2_147_483_647)]
not_found = {404: {"model": ErrorOutput, "description": "Ресурс не найден"}}


def get_service(request: Request) -> Accounting:
    return request.app.state.accounting


Service = Annotated[Accounting, Depends(get_service)]


@router.post("/projects", status_code=201)
def create_project(payload: ProjectInput, service: Service) -> ProjectCreated:
    return ProjectCreated(id=service.create_project(ProjectCard(**payload.model_dump())))


@router.put("/projects/{project_id}", status_code=204, responses=not_found)
def update_project(project_id: PathId, payload: ProjectInput, service: Service) -> Response:
    service.update_project(project_id, ProjectCard(**payload.model_dump()))
    return Response(status_code=204)


@router.get("/projects/{project_id}", responses=not_found)
def get_project(project_id: PathId, service: Service) -> ProjectOutput:
    card = service.get_project(project_id)
    return ProjectOutput(id=project_id, **asdict(card))


@router.post("/projects/{project_id}/events", status_code=201, responses=not_found)
def create_event(project_id: PathId, payload: EventInput, service: Service) -> EventCreated:
    event = EventDetails(
        **payload.model_dump(exclude={"participants", "attachments"}),
        participants=[Participant(**item.model_dump()) for item in payload.participants],
        attachments=[Attachment(**item.model_dump()) for item in payload.attachments],
    )
    event_id, count = service.create_event(project_id, event)
    return EventCreated(id=event_id, participant_count=count)


@router.get("/projects/{project_id}/events", responses=not_found)
def list_events(project_id: PathId, service: Service) -> list[EventOutput]:
    return [EventOutput.model_validate(event) for event in service.list_events(project_id)]


@indicator_router.post(
    "/projects/{project_id}/indicators", status_code=201,
    response_model=IndicatorCreated, responses=not_found,
)
def create_indicator(project_id: PathId, payload: IndicatorInput, service: Service) -> Response:
    indicator_id, deviation, warning = service.create_indicator(
        project_id, IndicatorDetails(**payload.model_dump()),
    )
    result = IndicatorCreated(
        **payload.model_dump(exclude={"event_id"}), id=f"ind_{indicator_id}",
        deviation_pct=deviation, warning=warning,
    )
    return IndicatorJSONResponse(result, status_code=201)


@router.post("/reports", status_code=201, responses=not_found)
def create_report(payload: ReportInput, service: Service) -> ReportCreated:
    draft = service.create_report(payload.project_id, payload.period_start, payload.period_end)
    return ReportCreated.model_validate(draft)


@router.get("/reports/{report_id}", responses=not_found)
def get_report(report_id: PathId, service: Service) -> ReportOutput:
    return ReportOutput.model_validate(service.get_report(report_id))


@router.post("/reports/{report_id}/submit", status_code=204, responses={
    **not_found,
    400: {"model": ErrorOutput, "description": "Недостаточная полнота отчёта"},
    409: {"model": ErrorOutput, "description": "Отчёт уже утверждён"},
})
def submit_report(report_id: PathId, service: Service) -> Response:
    service.submit_report(report_id)
    return Response(status_code=204)


router.include_router(indicator_router)
