from fastapi import APIRouter

from delonko.api.event_routes import event_router
from delonko.api.project_routes import project_router
from delonko.api.report_routes import report_router
from delonko.api.schemas import ValidationErrorOutput


router = APIRouter(prefix="/api/v1", responses={
    422: {"model": ValidationErrorOutput, "description": "Ошибка валидации"},
})
router.include_router(project_router)
router.include_router(event_router)
router.include_router(report_router)
