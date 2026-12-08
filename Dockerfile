FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Install dependencies first for better layer caching
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Copy application source and install the project package
COPY src ./src
COPY README.md ./
RUN uv sync --locked --no-dev

# Create directory for persistent SQLite data
RUN mkdir -p /app/data

ENV DATABASE_URL=sqlite:///data/recon.db
EXPOSE 8000

CMD ["uv", "run", "--no-sync", "fastapi", "run", "src/recon/main.py", "--host", "0.0.0.0", "--port", "8000"]
