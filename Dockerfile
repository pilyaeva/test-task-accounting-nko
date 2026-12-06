FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt requirements-test.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY delonko/ delonko/
COPY migrations/ migrations/
COPY alembic.ini ./

FROM base AS test
RUN pip install --no-cache-dir -r requirements-test.txt
COPY tests/ tests/
CMD ["python", "-m", "pytest", "-q"]

FROM base AS runtime
RUN useradd --system --no-create-home app
USER app
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn delonko.main:app --host 0.0.0.0 --port 8000"]
