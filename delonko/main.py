from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine

from delonko.api.routes import router
from delonko.application.errors import IncompleteReport, NotFound, ReportAlreadyApproved, UnknownCategory
from delonko.application.event_service import EventService
from delonko.application.project_service import ProjectService
from delonko.application.report_service import ReportService
from delonko.infrastructure.config import database_url, participant_categories
from delonko.infrastructure.repository import Database


ERROR_STATUS = {
    NotFound: 404,
    IncompleteReport: 400,
    ReportAlreadyApproved: 409,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = create_engine(
        database_url(), isolation_level="READ COMMITTED", pool_pre_ping=True, hide_parameters=True,
    )
    try:
        transaction = Database(engine).transaction
        app.state.project_service = ProjectService(transaction)
        app.state.event_service = EventService(transaction, participant_categories())
        app.state.report_service = ReportService(transaction)
        yield
    finally:
        engine.dispose()


app = FastAPI(title="ДелоНКО", version="1.0", lifespan=lifespan)
app.include_router(router)


async def handle_application_error(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=ERROR_STATUS[type(exc)])


for error_type in ERROR_STATUS:
    app.add_exception_handler(error_type, handle_application_error)


@app.exception_handler(UnknownCategory)
async def handle_unknown_category(request: Request, exc: UnknownCategory) -> JSONResponse:
    return JSONResponse({"detail": [{
        "loc": ["body", "participants", exc.participant_index, "category"],
        "msg": str(exc),
        "type": "value_error",
    }]}, status_code=422)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse({"detail": details}, status_code=422)
