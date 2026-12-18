FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim-bookworm
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 MAY_CACHE_DIR=/tmp/may-audio
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libstdc++6 ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=frontend /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock /app/backend/
COPY --from=ghcr.io/astral-sh/uv:0.12.23 /uv /usr/local/bin/uv
RUN uv sync --project backend --frozen --no-dev --no-editable
COPY backend/app /app/backend/app
COPY --from=frontend /build/dist /app/frontend/dist
RUN useradd --create-home may
USER may
EXPOSE 8000
CMD ["sh", "-c", "exec backend/.venv/bin/uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000}"]
