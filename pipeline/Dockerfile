FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTEST_ADDOPTS="-p no:cacheprovider"

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pipeline ./pipeline
COPY tests ./tests

# Sin root. Escribe en artefactos/ y docs/ml/ (volúmenes); en Linux, si el dueño del host no es el uid 10001, usa `user:` en compose.
RUN useradd --system --uid 10001 --no-create-home app
USER app

# Sin CMD: se ejecuta con `docker compose run --rm pipeline python -m pipeline.<módulo>`
