from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from delonko.api.routing import NOT_FOUND_RESPONSE, PathId
from delonko.api.schemas import ErrorOutput, ReportCreated, ReportInput, ReportOutput
from delonko.application.report_service import ReportOperations


report_router = APIRouter()


def get_report_service(request: Request) -> ReportOperations:
    return request.app.state.report_service


Reports = Annotated[ReportOperations, Depends(get_report_service)]


@report_router.post("/reports", status_code=201, responses=NOT_FOUND_RESPONSE)
def create_report(payload: ReportInput, service: Reports) -> ReportCreated:
    draft = service.create_report(payload.project_id, payload.period_start, payload.period_end)
    return ReportCreated.model_validate(draft)


@report_router.get("/reports/{report_id}", responses=NOT_FOUND_RESPONSE)
def get_report(report_id: PathId, service: Reports) -> ReportOutput:
    return ReportOutput.model_validate(service.get_report(report_id))


@report_router.post("/reports/{report_id}/submit", status_code=204, responses={
    **NOT_FOUND_RESPONSE,
    400: {"model": ErrorOutput, "description": "Недостаточная полнота отчёта"},
    409: {"model": ErrorOutput, "description": "Отчёт уже утверждён"},
})
def submit_report(report_id: PathId, service: Reports) -> Response:
    service.submit_report(report_id)
    return Response(status_code=204)
