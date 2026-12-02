#!/usr/bin/env bash
# Cloud Shell. Gobierno y costos (criterio A4): rol de Lector, etiquetas y presupuesto con alertas.
# Uso: PROFESOR_EMAIL=<correo del profesor en Azure/Entra> ALERTA_EMAIL=<tu correo> bash azure/scripts/03_gobierno.sh
# Despues toma capturas de: IAM del grupo de recursos (asignaciones de roles), las etiquetas y el presupuesto.
set -euo pipefail

: "${PROFESOR_EMAIL:?define PROFESOR_EMAIL}"
: "${ALERTA_EMAIL:?define ALERTA_EMAIL}"
RG=${RG:-rg-robos-leon}
PRESUPUESTO=${PRESUPUESTO:-20}   # USD al mes; ajusta a tu credito de estudiante
ETIQUETAS=${ETIQUETAS:-"proyecto=robos-leon curso=ingenieria-software entorno=examen responsable=192118-8"}

SUB=$(az account show --query id -o tsv)
SCOPE="/subscriptions/$SUB/resourceGroups/$RG"

# 1) Lector sobre el grupo de recursos
az role assignment create --assignee "$PROFESOR_EMAIL" --role Reader --scope "$SCOPE"
az role assignment list --scope "$SCOPE" --role Reader -o table

# 2) Etiquetas en el grupo y en todos sus recursos
az group update -n "$RG" --tags $ETIQUETAS
for id in $(az resource list -g "$RG" --query "[].id" -o tsv); do
  az tag update --resource-id "$id" --operation merge --tags $ETIQUETAS >/dev/null
done
az resource list -g "$RG" --query "[].{nombre:name,tipo:type,etiquetas:tags}" -o json

# 3) Presupuesto mensual con alertas al 50, 80 y 100 %
# ponytail: si la suscripcion de estudiante bloquea este comando, crealo en el portal
# (Cost Management + Billing > Budgets) con las mismas alertas y captura la pantalla.
INICIO=$(date -u +%Y-%m-01)
az consumption budget create --budget-name presupuesto-robos --category cost \
  --amount "$PRESUPUESTO" --time-grain monthly \
  --start-date "$INICIO" --end-date "$(date -u -d '+1 year' +%Y-%m-01)" \
  --resource-group "$RG" \
  --notifications "{\"a50\":{\"enabled\":true,\"operator\":\"GreaterThan\",\"threshold\":50,\"contactEmails\":[\"$ALERTA_EMAIL\"]},\"a80\":{\"enabled\":true,\"operator\":\"GreaterThan\",\"threshold\":80,\"contactEmails\":[\"$ALERTA_EMAIL\"]},\"a100\":{\"enabled\":true,\"operator\":\"GreaterThan\",\"threshold\":100,\"contactEmails\":[\"$ALERTA_EMAIL\"]}}"
az consumption budget show --budget-name presupuesto-robos --resource-group "$RG" -o table
