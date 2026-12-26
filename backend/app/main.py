"""Builds the FastAPI app."""

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import progress, projects, reports, sessions
from .config import Limits, Settings, load_settings
from .db import Database
from .docs_source.questions import DocsService
from .errors import UserError
from .llm.base import LLMProvider
from .growth.service import GrowthService
from .interview.answers import AnswerService
from .interview.sessions import SessionService
from .llm.client import LLMClient
from .llm.fake import FakeProvider
from .llm.limits import RateLimiter
from .llm.openai_compat import OpenAICompatibleProvider
from .live.fetch import fetch_page
from .live.page import PageReader
from .memory.daily import DailyService
from .memory.gaps import GapService
from .report.service import ReportService
from .repo.fetch import Fetcher, fetch_repo
from .repo.service import ProjectService
from .sample import fill_with_samples


def create_app(
    settings: Settings | None = None,
    provider: LLMProvider | None = None,
    fetch: Fetcher = fetch_repo,
    read_page: PageReader = fetch_page,
) -> FastAPI:
    settings = settings or load_settings()
    app = FastAPI(title="Defend It", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.settings = settings
    db = app.state.db = Database(settings.db_path)
    llm = LLMClient(
        provider or make_provider(settings),
        RateLimiter(db, settings.limits if settings.mode == "real" else Limits(0, 0, 0, 0)),
        settings.max_request_tokens,
        model=settings.llm_model if settings.mode == "real" else "fake",
    )
    app.state.projects = ProjectService(db, fetch, read_page)
    app.state.gaps = GapService(db)
    app.state.sessions = SessionService(db, llm, app.state.projects, app.state.gaps, DocsService(db, read_page))
    app.state.answers = AnswerService(db, llm)
    app.state.daily = DailyService(db, app.state.gaps)
    app.state.growth = GrowthService(db, app.state.projects, app.state.gaps)
    app.state.reports = ReportService(db, llm, app.state.sessions)
    if settings.mode == "sample":
        fill_with_samples(db, app.state.projects, app.state.sessions, app.state.answers, app.state.reports)

    @app.exception_handler(UserError)
    def show_user_error(request: Request, error: UserError) -> JSONResponse:
        return JSONResponse({"detail": error.message}, status_code=error.status)

    @app.get("/api/health")
    def health() -> dict:
        db.one("SELECT 1 AS ok")
        return {"status": "ok", "mode": settings.mode}

    for module in (projects, sessions, reports, progress):
        app.include_router(module.router)

    @app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
    def unknown_api(path: str) -> JSONResponse:
        return JSONResponse({"detail": "Not found."}, status_code=404)

    _serve_frontend(app, settings)
    return app


def make_provider(settings: Settings) -> LLMProvider:
    if settings.mode != "real":
        return FakeProvider()
    return OpenAICompatibleProvider(
        settings.llm_base_url, settings.llm_api_key, settings.llm_model, settings.llm_reasoning_effort
    )


def _serve_frontend(app: FastAPI, settings: Settings) -> None:
    """Serve the built frontend if it exists. In development Vite serves it instead."""
    index = settings.frontend_dir / "index.html"
    if not index.exists():
        return
    app.mount("/assets", StaticFiles(directory=settings.frontend_dir / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str) -> FileResponse:
        return FileResponse(index)
