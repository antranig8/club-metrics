FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_LINK_MODE=copy PYTHONUNBUFFERED=1 PATH=/app/.venv/bin:$PATH

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY alembic.ini ./
COPY backend ./backend
RUN uv sync --frozen --no-dev --no-editable

RUN useradd --create-home app
USER app
CMD ["sh", "-c", "alembic upgrade head && exec club-metrics worker"]
