FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.19 /uv /uvx /bin/

WORKDIR /app

ENV UV_PYTHON=/usr/local/bin/python
ENV UV_PYTHON_DOWNLOADS=never


COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY src ./src
COPY README.md ./
RUN uv sync --locked --no-dev

COPY frontend ./frontend
COPY data ./data

RUN mkdir -p /app/data/db

ENV DATABASE_URL=sqlite:///data/db/recon.db

EXPOSE 8000

CMD ["uv", "run", "--no-sync", "uvicorn", "recon.main:app", "--host", "0.0.0.0", "--port", "8000"]
