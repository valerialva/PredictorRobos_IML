#!/usr/bin/env bash
# Dentro de la VM. Trae el codigo nuevo y reconstruye el stack (conserva .env y la base).
set -euo pipefail
cd "${DIR:-$HOME/robos}"
D="docker"; docker ps >/dev/null 2>&1 || D="sudo docker"
git pull --ff-only
$D compose -f docker-compose.yml -f docker-compose.azure.yml up -d --build
$D compose -f docker-compose.yml -f docker-compose.azure.yml ps
curl -fsS http://localhost/api/health && echo
