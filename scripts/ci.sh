#!/usr/bin/env bash
# SC-010 L3: todas las pruebas del repo en un stack aislado y desechable (proyecto compose `robos_ci`, volumen propio, se borra al final).
# Lo usa .github/workflows/ci.yml y también corre local. No toca el stack ni la base reales: se niega si el puerto 8080 está ocupado.
# Variables (se generan si faltan): POSTGRES_USER/DB/PASSWORD, JWT_SECRET, APP_DB_PASSWORD, PIPELINE_ML_PASSWORD, SEED_PASSWORD. Uso: scripts/ci.sh
set -eu
cd "$(dirname "$0")/.."
export COMPOSE_PROJECT_NAME=robos_ci
export POSTGRES_USER=${POSTGRES_USER:-ci} POSTGRES_DB=${POSTGRES_DB:-riesgo_robos}
export POSTGRES_PASSWORD=${POSTGRES_PASSWORD:-ci-$(openssl rand -hex 8)} JWT_SECRET=${JWT_SECRET:-$(openssl rand -hex 32)}
export APP_DB_PASSWORD=${APP_DB_PASSWORD:-$(openssl rand -hex 16)} PIPELINE_ML_PASSWORD=${PIPELINE_ML_PASSWORD:-$(openssl rand -hex 16)} SEED_PASSWORD=${SEED_PASSWORD:-ci-$(openssl rand -hex 8)}
ENVF=$(mktemp); trap 'docker compose --env-file "$ENVF" --profile test --profile batch down -v >/dev/null 2>&1; rm -f "$ENVF"' EXIT
env | grep -E '^(POSTGRES_|JWT_SECRET|APP_DB_PASSWORD|PIPELINE_ML_PASSWORD|SEED_PASSWORD)' > "$ENVF"
if (echo > /dev/tcp/127.0.0.1/8080) 2>/dev/null; then echo "El puerto 8080 está ocupado (¿stack real arriba?). Haz 'docker compose down' o corre el CI en GitHub."; exit 2; fi
dc() { docker compose --env-file "$ENVF" "$@"; }
paso() { echo; echo "######## $1"; }

paso "Stack: db, api, web"
dc up -d --build
for _ in $(seq 1 60); do curl -sf localhost:8080/api/health >/dev/null && break; sleep 2; done
curl -sf localhost:8080/api/health >/dev/null || { dc logs api | tail -30; exit 1; }
dc exec -T api python -m app.seed

paso "API real (curl, 401/403/200 por rol + CRUD)"
scripts/prueba_api.sh

paso "Riesgo con predicciones sintéticas (base riesgo_robos_test)"
scripts/prueba_riesgo.sh

paso "Front (smoke)"
scripts/prueba_front.sh

paso "pytest de la API (base _test)"
dc --profile test run --rm -e SEED_PASSWORD api_test python -m pytest app/tests -q

paso "pytest del pipeline (base _test)"
dc run --rm pipeline python -m pytest -q

echo; echo "CI: TODO OK"
