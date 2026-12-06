from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from delonko.api.routing import NOT_FOUND_RESPONSE, PathId
from delonko.api.schemas import ProjectCreated, ProjectInput, ProjectOutput
from delonko.application.project_service import ProjectOperations
from delonko.domain import ProjectCard


project_router = APIRouter()


def get_project_service(request: Request) -> ProjectOperations:
    return request.app.state.project_service


Projects = Annotated[ProjectOperations, Depends(get_project_service)]


@project_router.post("/projects", status_code=201)
def create_project(payload: ProjectInput, service: Projects) -> ProjectCreated:
    return ProjectCreated(id=service.create_project(ProjectCard(**payload.model_dump())))


@project_router.put("/projects/{project_id}", status_code=204, responses=NOT_FOUND_RESPONSE)
def update_project(project_id: PathId, payload: ProjectInput, service: Projects) -> Response:
    service.update_project(project_id, ProjectCard(**payload.model_dump()))
    return Response(status_code=204)


@project_router.get("/projects/{project_id}", responses=NOT_FOUND_RESPONSE)
def get_project(project_id: PathId, service: Projects) -> ProjectOutput:
    card = service.get_project(project_id)
    return ProjectOutput(id=project_id, **asdict(card))
