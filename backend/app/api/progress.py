from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ..interview.levels import Level, Role
from .owner import Owner

router = APIRouter(prefix="/api", tags=["progress"])


@router.get("/gaps")
def open_gaps(owner: Owner, request: Request) -> list[dict]:
    return request.app.state.gaps.search(owner, status="open")


@router.get("/daily/{day}")
def daily_question(day: str, owner: Owner, request: Request) -> dict:
    return request.app.state.daily.today(owner, day)


class DailyAnswer(BaseModel):
    text: str = Field(max_length=5_000)


@router.post("/daily/{day}")
def answer_daily(day: str, body: DailyAnswer, owner: Owner, request: Request) -> dict:
    return request.app.state.daily.answer(owner, day, body.text)


@router.get("/growth")
def growth_summary(owner: Owner, request: Request) -> dict | None:
    return request.app.state.growth.summary(owner)


@router.get("/projects/{project_id}/growth")
def growth(project_id: int, owner: Owner, request: Request, role: Role | None = None, level: Level | None = None) -> dict:
    return request.app.state.growth.view(owner, project_id, role, level)


class Target(BaseModel):
    role: Role
    level: Level
    target: int


@router.put("/projects/{project_id}/target")
def set_target(project_id: int, body: Target, owner: Owner, request: Request) -> dict:
    return request.app.state.growth.set_target(owner, project_id, body.role, body.level, body.target)
