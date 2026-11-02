FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pipeline ./pipeline
COPY tests ./tests

# Sin CMD: se ejecuta con `docker compose run --rm pipeline python -m pipeline.<módulo>`
