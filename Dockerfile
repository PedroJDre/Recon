FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock* README.md* ./
COPY src ./src
COPY data ./data
COPY frontend ./frontend

RUN uv sync --frozen --no-dev || uv sync --no-dev

ENV PYTHONPATH=/app/src

EXPOSE 8000

CMD ["uv", "run", "--no-sync", "uvicorn", "recon.main:app", "--host", "0.0.0.0", "--port", "8000"]
