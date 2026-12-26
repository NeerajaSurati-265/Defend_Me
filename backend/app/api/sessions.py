from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Request
from pydantic import BaseModel, Field

from ..interview.levels import Level, Role
from .owner import Owner

router = APIRouter(prefix="/api/sessions", tags=["interviews"])


class NewSession(BaseModel):
    project_id: int
    role: Role
    level: Level
    resume_text: str = Field(default="", max_length=5_000)


@router.post("")
def create_session(body: NewSession, owner: Owner, request: Request, background: BackgroundTasks) -> dict:
    sessions = request.app.state.sessions
    session_id = sessions.create(owner, body.project_id, body.role, body.level, body.resume_text)
    background.add_task(sessions.prepare, owner, session_id)
    return {"id": session_id}


@router.post("/{session_id}/prepare")
def prepare_again(session_id: int, owner: Owner, request: Request, background: BackgroundTasks) -> dict:
    sessions = request.app.state.sessions
    sessions.restart(owner, session_id)
    background.add_task(sessions.prepare, owner, session_id)
    return {"id": session_id}


@router.get("/{session_id}")
def get_session(session_id: int, owner: Owner, request: Request) -> dict:
    return request.app.state.sessions.view(owner, session_id)


class NewAnswer(BaseModel):
    text: str = Field(max_length=20_000)
    input_mode: Literal["typed", "voice"] = "typed"


@router.post("/questions/{question_id}/answer")
def answer_question(question_id: int, body: NewAnswer, owner: Owner, request: Request) -> dict:
    return request.app.state.answers.submit(owner, question_id, body.text, body.input_mode)


class FollowUpAnswer(NewAnswer):
    follow_up_id: int


@router.post("/questions/{question_id}/follow-up")
def answer_follow_up(question_id: int, body: FollowUpAnswer, owner: Owner, request: Request) -> dict:
    return request.app.state.answers.reply(owner, question_id, body.follow_up_id, body.text, body.input_mode)


@router.post("/questions/{question_id}/judge")
def judge_again(question_id: int, owner: Owner, request: Request) -> dict:
    """Judge an answer that was saved while the AI limit was used up."""
    return request.app.state.answers.judge(owner, question_id)
