#!/usr/bin/env bash
# R9: recrear `web` (con --no-deps: `--build` sin él reconstruye y recrea también `api`) no debe reiniciar `api` ni dejar /api/health sin responder 200 más de 2 s.
# Recrea `web` (docker compose up -d --build --no-deps web) y mide; CMD_WEB="" prueba el comando anterior (falla). Requiere el stack levantado. Uso: scripts/prueba_arranque.sh
set -u
cd "$(dirname "$0")/.."
inicio_api() { docker inspect -f '{{.State.StartedAt}}' "$(docker compose ps -q api)"; }
antes=$(inicio_api)
t0=$(date +%s)
docker compose up -d --build ${CMD_WEB---no-deps} web >/dev/null 2>&1
caido=0
for _ in $(seq 1 60); do
  c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 localhost:8080/api/health)
  [ "$c" = 200 ] && break
  caido=$((caido + 1)); sleep 1
done
despues=$(inicio_api)
fallos=0
if [ "$antes" = "$despues" ]; then echo "ok    api no se reinició"; else echo "FALLA api se reinició ($antes -> $despues)"; fallos=$((fallos + 1)); fi
if [ "$caido" -le 2 ]; then echo "ok    /api/health sin 200 durante $caido s"; else echo "FALLA /api/health sin 200 durante $caido s (máximo 2)"; fallos=$((fallos + 1)); fi
echo "total $(( $(date +%s) - t0 )) s, fallos: $fallos"
[ "$fallos" = 0 ]
