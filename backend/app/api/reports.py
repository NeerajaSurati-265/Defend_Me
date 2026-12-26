from fastapi import APIRouter, Request

from .owner import Owner

router = APIRouter(prefix="/api", tags=["reports"])


@router.get("/history")
def history(owner: Owner, request: Request, project_id: int | None = None) -> list[dict]:
    return request.app.state.reports.history(owner, project_id)


@router.get("/reports/{session_id}")
def get_report(session_id: int, owner: Owner, request: Request) -> dict:
    return request.app.state.reports.view(owner, session_id)


@router.post("/reports/{session_id}")
def create_report(session_id: int, owner: Owner, request: Request) -> dict:
    return request.app.state.reports.create(owner, session_id)
