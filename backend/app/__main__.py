"""Run with: uv run python -m app"""

import uvicorn

from .config import load_settings
from .main import create_app

if __name__ == "__main__":
    settings = load_settings()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)
