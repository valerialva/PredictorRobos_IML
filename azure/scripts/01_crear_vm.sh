#!/usr/bin/env bash
# Cloud Shell (portal.azure.com, icono >_). Crea el grupo de recursos y la VM.
# Uso: bash azure/scripts/01_crear_vm.sh
set -euo pipefail

RG=${RG:-rg-robos-leon}
VM=${VM:-vm-robos}
REGION=${REGION:-chilecentral}   # la politica de la suscripcion limita las regiones (ver despliegue_azure.md)
TAMANO=${TAMANO:-Standard_B2as_v2}
ETIQUETAS=${ETIQUETAS:-"proyecto=robos-leon curso=ingenieria-software entorno=examen responsable=192118-8"}

az group create -n "$RG" -l "$REGION" --tags $ETIQUETAS
az vm create -g "$RG" -n "$VM" --image Ubuntu2204 --size "$TAMANO" \
  --admin-username azureuser --generate-ssh-keys --tags $ETIQUETAS
az vm open-port -g "$RG" -n "$VM" --port 80 --priority 900
# SSH (22) queda abierto por defecto: restringelo a tu IP si puedes.

# ponytail: si az vm create falla al leer la IP (ResourceNotFound) la VM si existe; esta linea la muestra.
az vm list -g "$RG" -d -o table
