#!/usr/bin/env bash
# Dentro de la VM (ssh azureuser@<IP>). Instala Docker, clona, crea el .env y levanta el stack.
# Uso:  AZURE_VM_IP=<ip publica> REPO_URL=https://<usuario>:<token>@github.com/valerialva/PredictorRobos_IML.git \
#       bash 02_desplegar_vm.sh
# El token es de GitHub, fine-grained, solo lectura de este repo. No se guarda en el repositorio.
set -euo pipefail

: "${AZURE_VM_IP:?define AZURE_VM_IP}"
: "${REPO_URL:?define REPO_URL}"
RAMA=${RAMA:-feat/entrega-2p}
DIR=${DIR:-$HOME/robos}

command -v docker >/dev/null || { curl -fsSL https://get.docker.com | sudo sh; sudo usermod -aG docker "$USER"; }
# Si Docker se acaba de instalar, el grupo aplica en una sesion nueva: usa sudo en esta.
D="docker"; docker ps >/dev/null 2>&1 || D="sudo docker"

[ -d "$DIR/.git" ] || git clone -b "$RAMA" "$REPO_URL" "$DIR"
cd "$DIR"

if [ ! -f .env ]; then
  umask 077
  cat > .env <<EOF
POSTGRES_USER=riesgo
POSTGRES_PASSWORD=$(openssl rand -hex 16)
POSTGRES_DB=riesgo_robos
APP_DB_PASSWORD=$(openssl rand -hex 16)
JWT_SECRET=$(openssl rand -hex 32)
PIPELINE_ML_PASSWORD=$(openssl rand -hex 16)
CLAUDE_LECTOR_PASSWORD=$(openssl rand -hex 16)
SEED_PASSWORD=$(openssl rand -hex 8)
AZURE_VM_IP=$AZURE_VM_IP
EOF
  echo "Se creo .env. SEED_PASSWORD (contrasena de los 3 usuarios de ejemplo):"
  grep '^SEED_PASSWORD=' .env
fi

$D compose -f docker-compose.yml -f docker-compose.azure.yml up -d --build
$D compose -f docker-compose.yml -f docker-compose.azure.yml ps
curl -fsS "http://localhost/api/health" && echo
