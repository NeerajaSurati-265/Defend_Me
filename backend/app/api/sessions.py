from fastapi import APIRouter, BackgroundTasks, Request
from pydantic import BaseModel

from ..interview.levels import Level, Role
from .owner import Owner

router = APIRouter(prefix="/api/sessions", tags=["interviews"])


class NewSession(BaseModel):
    project_id: int
    role: Role
    level: Level


@router.post("")
def create_session(body: NewSession, owner: Owner, request: Request, background: BackgroundTasks) -> dict:
    sessions = request.app.state.sessions
    session_id = sessions.create(owner, body.project_id, body.role, body.level)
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
