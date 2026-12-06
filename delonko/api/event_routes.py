import json
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.routing import APIRoute

from delonko.api.routing import NOT_FOUND_RESPONSE, PathId
from delonko.api.schemas import EventCreated, EventInput, EventOutput, IndicatorCreated, IndicatorInput
from delonko.application.event_service import EventOperations
from delonko.domain import Attachment, EventDetails, IndicatorDetails, Participant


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


event_router = APIRouter()
indicator_router = APIRouter(route_class=DecimalJSONRoute)


def get_event_service(request: Request) -> EventOperations:
    return request.app.state.event_service


Events = Annotated[EventOperations, Depends(get_event_service)]


@event_router.post("/projects/{project_id}/events", status_code=201, responses=NOT_FOUND_RESPONSE)
def create_event(project_id: PathId, payload: EventInput, service: Events) -> EventCreated:
    event = EventDetails(
        **payload.model_dump(exclude={"participants", "attachments"}),
        participants=[Participant(**item.model_dump()) for item in payload.participants],
        attachments=[Attachment(**item.model_dump()) for item in payload.attachments],
    )
    event_id, count = service.create_event(project_id, event)
    return EventCreated(id=event_id, participant_count=count)


@event_router.get("/projects/{project_id}/events", responses=NOT_FOUND_RESPONSE)
def list_events(project_id: PathId, service: Events) -> list[EventOutput]:
    return [EventOutput.model_validate(event) for event in service.list_events(project_id)]


@indicator_router.post(
    "/projects/{project_id}/indicators", status_code=201,
    response_model=IndicatorCreated, responses=NOT_FOUND_RESPONSE,
)
def create_indicator(project_id: PathId, payload: IndicatorInput, service: Events) -> Response:
    indicator_id, deviation, warning = service.create_indicator(
        project_id, IndicatorDetails(**payload.model_dump()),
    )
    result = IndicatorCreated(
        **payload.model_dump(exclude={"event_id"}), id=f"ind_{indicator_id}",
        deviation_pct=deviation, warning=warning,
    )
    return IndicatorJSONResponse(result, status_code=201)


event_router.include_router(indicator_router)
