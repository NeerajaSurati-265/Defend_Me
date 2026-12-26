"""Builds the FastAPI app."""

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import projects
from .config import Settings, load_settings
from .db import Database
from .errors import UserError
from .llm.base import LLMProvider
from .llm.fake import FakeProvider
from .repo.fetch import Fetcher, fetch_repo
from .repo.service import ProjectService


def create_app(
    settings: Settings | None = None,
    provider: LLMProvider | None = None,
    fetch: Fetcher = fetch_repo,
) -> FastAPI:
    settings = settings or load_settings()
    app = FastAPI(title="Defend It", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.settings = settings
    app.state.db = Database(settings.db_path)
    app.state.provider = provider or FakeProvider()
    app.state.projects = ProjectService(app.state.db, fetch)

    @app.exception_handler(UserError)
    def show_user_error(request: Request, error: UserError) -> JSONResponse:
        return JSONResponse({"detail": error.message}, status_code=error.status)

    @app.get("/api/health")
    def health() -> dict:
        app.state.db.one("SELECT 1 AS ok")
        return {"status": "ok", "mode": settings.mode}

    app.include_router(projects.router)

    @app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
    def unknown_api(path: str) -> JSONResponse:
        return JSONResponse({"detail": "Not found."}, status_code=404)

    _serve_frontend(app, settings)
    return app


def _serve_frontend(app: FastAPI, settings: Settings) -> None:
    """Serve the built frontend if it exists. In development Vite serves it instead."""
    index = settings.frontend_dir / "index.html"
    if not index.exists():
        return
    app.mount("/assets", StaticFiles(directory=settings.frontend_dir / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str) -> FileResponse:
        return FileResponse(index)
