from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from .owner import Owner

router = APIRouter(prefix="/api/projects", tags=["projects"])


class OpenProject(BaseModel):
    repo_url: str = Field(max_length=300)
    live_url: str = Field(default="", max_length=500)


@router.post("")
def open_project(body: OpenProject, owner: Owner, request: Request) -> dict:
    return request.app.state.projects.open(owner, body.repo_url, body.live_url)


@router.get("")
def list_projects(owner: Owner, request: Request) -> list[dict]:
    return request.app.state.projects.list(owner)


@router.get("/{project_id}")
def get_project(project_id: int, owner: Owner, request: Request) -> dict:
    return request.app.state.projects.get(owner, project_id)
