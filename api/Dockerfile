FROM python:3.12-slim

# Sin .pyc ni caché de pytest: el proceso corre sin root y /app no es suyo.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTEST_ADDOPTS="-p no:cacheprovider"

WORKDIR /app

# DEV=1 (solo api_test) instala también pytest y httpx; producción no los lleva.
ARG DEV=0
COPY requirements.txt requirements-dev.txt ./
RUN if [ "$DEV" = "1" ]; then pip install --no-cache-dir -r requirements-dev.txt; \
    else pip install --no-cache-dir -r requirements.txt; fi

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app

RUN useradd --system --uid 10001 --no-create-home app
USER app

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
