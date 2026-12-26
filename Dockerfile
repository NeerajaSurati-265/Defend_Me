# 1. Build the screens
FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2. The app
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
WORKDIR /app/backend
ENV UV_PYTHON=/usr/local/bin/python3.13 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy \
    TIKTOKEN_CACHE_DIR=/app/tiktoken PYTHONUNBUFFERED=1
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev
# Keep the token vocabulary in the image, so counting works from the first start.
RUN .venv/bin/python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"
COPY backend/app ./app
COPY --from=frontend /build/dist /app/frontend/dist

RUN useradd --uid 1000 --no-create-home app && mkdir /data && chown app /data
USER app
ENV HOST=0.0.0.0 PORT=8002 DATA_DIR=/data
VOLUME /data
EXPOSE 8002
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s CMD [".venv/bin/python", "-c", \
  "import os, urllib.request; urllib.request.urlopen(f\"http://127.0.0.1:{os.environ['PORT']}/api/health\", timeout=4)"]
CMD [".venv/bin/python", "-m", "app"]
