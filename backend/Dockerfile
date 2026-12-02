FROM python:3.12.12-slim
WORKDIR /app
RUN pip install --no-cache-dir uv==0.9.13
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend/ ./
EXPOSE 8000
CMD ["sh", "-c", "uv run --no-sync alembic upgrade head && uv run --no-sync python -m app.services.seed && uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port 8000"]
