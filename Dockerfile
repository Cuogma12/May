# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM node:22-bookworm-slim AS pot-provider
ADD --checksum=sha256:1f2ae9ec39405b8e80397dfc2551f58deed09d8dff4b2b8fbc314df8e091c0a1 \
    https://codeload.github.com/Brainicism/bgutil-ytdlp-pot-provider/tar.gz/refs/tags/2.0.2 /tmp/provider.tar.gz
RUN mkdir /provider && tar -xzf /tmp/provider.tar.gz --strip-components=1 -C /provider
WORKDIR /provider/server
RUN npm ci --no-audit --no-fund && npx tsc && npm prune --omit=dev --ignore-scripts \
    && node build/generate_once.js --version

FROM python:3.13-slim-bookworm
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 MAY_CACHE_DIR=/tmp/may-audio XDG_CACHE_HOME=/tmp/may-cache
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libstdc++6 ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=frontend /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock /app/backend/
COPY --from=ghcr.io/astral-sh/uv:0.12.23 /uv /usr/local/bin/uv
RUN uv sync --project backend --frozen --no-dev --no-editable --extra youtube
COPY --from=pot-provider /provider/server/build /opt/bgutil/server/build
COPY --from=pot-provider /provider/server/node_modules /opt/bgutil/server/node_modules
COPY --from=pot-provider /provider/server/package.json /opt/bgutil/server/package.json
COPY --from=pot-provider /provider/LICENSE /opt/bgutil/LICENSE
RUN node /opt/bgutil/server/build/generate_once.js --version
COPY backend/app /app/backend/app
COPY --from=frontend /build/dist /app/frontend/dist
RUN useradd --create-home may && usermod -a -G 1000 may
USER may
EXPOSE 8000
CMD ["sh", "-c", "exec backend/.venv/bin/uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000}"]
