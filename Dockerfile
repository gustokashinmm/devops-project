# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS builder

ENV VIRTUAL_ENV=/opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /build

COPY requirements.lock ./
RUN python -m venv "$VIRTUAL_ENV" \
    && python -m pip install --no-cache-dir -r requirements.lock

COPY pyproject.toml README.md ./
COPY app/ app/
RUN python -m pip install --no-cache-dir --no-deps . \
    && python -m pip check

FROM python:3.12-slim-bookworm

ARG APP_VERSION=dev
ARG SOURCE_REVISION=unknown
ARG SOURCE_URL=https://github.com/gustokashinmm/devops-project
LABEL org.opencontainers.image.source="$SOURCE_URL" \
      org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$SOURCE_REVISION"
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_VERSION="$APP_VERSION" \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    LOG_LEVEL=info

RUN groupadd --system --gid 10001 appuser \
    && useradd --system --uid 10001 --gid appuser appuser
COPY --from=builder /opt/venv /opt/venv
USER appuser
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=12s --start-period=45s --retries=5 \
    CMD ["python", "-S", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['APP_PORT'] + '/health', timeout=5).close()"]
CMD ["python", "-m", "app"]
