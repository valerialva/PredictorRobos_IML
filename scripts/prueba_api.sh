#!/usr/bin/env bash
# Secuencia de pruebas de la API, repetible. Requiere `docker compose up -d` y el seed cargado
# (`docker compose exec api python -m app.seed`). Uso: scripts/prueba_api.sh [BASE_URL]
# Por defecto pasa por nginx (como el navegador): http://localhost:8080/api/v1
# Deja datos de prueba como eliminados/inactivos (borrado lógico); no toca los datos del seed.
set -u
BASE="${1:-http://localhost:8080/api/v1}"
TMP=$(mktemp)
trap 'rm -f "$TMP"' EXIT
fallos=0

# llamar ESPERADO DESCRIPCION METODO RUTA [JSON]
llamar() {
  local esperado=$1 desc=$2 metodo=$3 ruta=$4 datos=${5:-}
  local opts=(-s -o "$TMP" -w '%{http_code}' -X "$metodo" "$BASE$ruta")
  [ -n "$datos" ] && opts+=(-H 'Content-Type: application/json' -d "$datos")
  CODIGO=$(curl "${opts[@]}")
  if [ "$CODIGO" = "$esperado" ]; then echo "ok    $desc ($CODIGO)"
  else echo "FALLA $desc: esperado $esperado, obtenido $CODIGO"; cat "$TMP"; echo; fallos=$((fallos + 1)); fi
}
# contiene TEXTO: la última respuesta debe incluirlo
contiene() {
  if grep -qF -- "$1" "$TMP"; then echo "ok      contiene $1"
  else echo "FALLA   falta $1 en:"; cat "$TMP"; echo; fallos=$((fallos + 1)); fi
}
# primero CAMPO: primer valor numérico de "CAMPO" en la última respuesta
primero() { grep -o "\"$1\":[0-9]*" "$TMP" | head -1 | cut -d: -f2; }

echo "== Catálogos"
llamar 200 "GET tipos-robo" GET /tipos-robo
contiene CASA_HABITACION
ID_TIPO=$(primero id_tipo_robo)
llamar 200 "GET colonias" GET /colonias
ID_COL=$(primero id_colonia)
llamar 200 "GET colonias?q=centro (sin acentos)" GET "/colonias?q=CENTRO"
contiene "Centro Histórico"
llamar 200 "GET colonias?cartografia_validada=true" GET "/colonias?cartografia_validada=true"
llamar 422 "GET colonias page_size=1000" GET "/colonias?page_size=1000"

echo "== CRUD colonias"
NOMBRE="Colonia Prueba $(date +%s)"
llamar 201 "POST colonia" POST /colonias "{\"nombre_oficial\":\"$NOMBRE\",\"latitud\":21.12,\"longitud\":-101.68}"
ID_NUEVA=$(primero id_colonia)
llamar 409 "POST colonia duplicada" POST /colonias "{\"nombre_oficial\":\"$NOMBRE\"}"
llamar 422 "POST colonia solo latitud" POST /colonias '{"nombre_oficial":"X","latitud":21.12}'
llamar 422 "POST colonia fuera de León" POST /colonias '{"nombre_oficial":"X","latitud":19.0,"longitud":-99.0}'
llamar 200 "PATCH colonia" PATCH "/colonias/$ID_NUEVA" '{"cartografia_validada":true}'
contiene '"cartografia_validada":true'
llamar 422 "PATCH colonia vacío" PATCH "/colonias/$ID_NUEVA" '{}'
llamar 200 "GET colonia" GET "/colonias/$ID_NUEVA"
llamar 404 "GET colonia inexistente" GET /colonias/999999
llamar 204 "DELETE colonia (baja lógica)" DELETE "/colonias/$ID_NUEVA"
llamar 409 "DELETE colonia ya inactiva" DELETE "/colonias/$ID_NUEVA"

echo "== Accidentes: validaciones de alta"
OK="\"fecha_hecho\":\"2024-10-01\",\"id_tipo_robo\":$ID_TIPO,\"id_colonia\":$ID_COL,\"forma_accion\":\"SIN_VIOLENCIA\""
llamar 422 "POST con calle (RN3)" POST /accidentes "{$OK,\"calle\":\"Madero 123\"}"
contiene "Campo no permitido: calle"
llamar 422 "POST con dato personal" POST /accidentes "{$OK,\"nombre_victima\":\"X\"}"
llamar 422 "POST fecha futura" POST /accidentes "{\"fecha_hecho\":\"2999-01-01\",\"id_tipo_robo\":$ID_TIPO,\"id_colonia\":$ID_COL,\"forma_accion\":\"SIN_VIOLENCIA\"}"
llamar 422 "POST forma_accion fuera de catálogo" POST /accidentes "{\"fecha_hecho\":\"2024-10-01\",\"id_tipo_robo\":$ID_TIPO,\"id_colonia\":$ID_COL,\"forma_accion\":\"OTRA\"}"
llamar 422 "POST colonia inexistente" POST /accidentes "{\"fecha_hecho\":\"2024-10-01\",\"id_tipo_robo\":$ID_TIPO,\"id_colonia\":999999,\"forma_accion\":\"SIN_VIOLENCIA\"}"
llamar 422 "POST colonia inactiva" POST /accidentes "{\"fecha_hecho\":\"2024-10-01\",\"id_tipo_robo\":$ID_TIPO,\"id_colonia\":$ID_NUEVA,\"forma_accion\":\"SIN_VIOLENCIA\"}"
llamar 422 "POST tipo inexistente" POST /accidentes "{\"fecha_hecho\":\"2024-10-01\",\"id_tipo_robo\":999,\"id_colonia\":$ID_COL,\"forma_accion\":\"SIN_VIOLENCIA\"}"
llamar 422 "POST sin forma_accion" POST /accidentes "{\"fecha_hecho\":\"2024-10-01\",\"id_tipo_robo\":$ID_TIPO,\"id_colonia\":$ID_COL}"

echo "== Accidentes: ciclo de vida"
llamar 201 "POST accidente (encuesta)" POST /accidentes "{$OK}"
contiene '"origen":"ENCUESTA"'
contiene '"estado_colonia":"VALIDADA"'
ID=$(primero id_robo)
llamar 200 "PATCH forma_accion" PATCH "/accidentes/$ID" '{"forma_accion":"CON_VIOLENCIA"}'
contiene '"forma_accion":"CON_VIOLENCIA"'
llamar 200 "PATCH sin cambios reales (sin historial)" PATCH "/accidentes/$ID" '{"forma_accion":"CON_VIOLENCIA"}'
llamar 422 "PATCH origen no editable" PATCH "/accidentes/$ID" '{"origen":"CSV"}'
llamar 422 "PATCH vacío" PATCH "/accidentes/$ID" '{}'
llamar 422 "PATCH null en campo obligatorio" PATCH "/accidentes/$ID" '{"id_colonia":null}'
llamar 404 "PATCH inexistente" PATCH /accidentes/999999999 '{"forma_accion":"CON_VIOLENCIA"}'
llamar 422 "DELETE sin motivo" DELETE "/accidentes/$ID"
llamar 422 "DELETE motivo corto" DELETE "/accidentes/$ID?motivo=abc"
llamar 204 "DELETE con motivo (baja lógica)" DELETE "/accidentes/$ID?motivo=Registro%20duplicado"
llamar 404 "GET eliminado sin incluir_eliminados" GET "/accidentes/$ID"
llamar 200 "GET eliminado con incluir_eliminados" GET "/accidentes/$ID?incluir_eliminados=true"
contiene '"eliminado":true'
llamar 409 "PATCH sobre eliminado" PATCH "/accidentes/$ID" '{"forma_accion":"SIN_VIOLENCIA"}'
llamar 409 "DELETE ya eliminado" DELETE "/accidentes/$ID?motivo=Registro%20duplicado"
llamar 200 "POST restaurar" POST "/accidentes/$ID/restaurar"
contiene '"eliminado":false'
llamar 409 "POST restaurar vigente" POST "/accidentes/$ID/restaurar"
llamar 404 "POST restaurar inexistente" POST /accidentes/999999999/restaurar

echo "== Historial (RN2): CREAR, MODIFICAR, ELIMINAR, RESTAURAR = 4 filas"
llamar 200 "GET historial" GET "/accidentes/$ID/historial"
for accion in CREAR MODIFICAR ELIMINAR RESTAURAR; do contiene "\"accion\":\"$accion\""; done
contiene "Registro duplicado"
N=$(grep -o '"accion"' "$TMP" | wc -l | tr -d ' ')
[ "$N" = 4 ] && echo "ok      4 filas de historial" || { echo "FALLA   historial con $N filas"; fallos=$((fallos + 1)); }
llamar 404 "GET historial inexistente" GET /accidentes/999999999/historial

echo "== Listado"
llamar 200 "GET accidentes (defecto: vigentes)" GET /accidentes
contiene '"items"'
llamar 200 "GET accidentes con filtros" GET "/accidentes?desde=2020-01-01&hasta=2030-01-01&id_colonia=$ID_COL&id_tipo_robo=$ID_TIPO&origen=ENCUESTA&estado_colonia=VALIDADA&orden=asc&page=1&page_size=5"
llamar 200 "GET accidentes incluir_eliminados" GET "/accidentes?incluir_eliminados=true"
llamar 422 "GET accidentes desde > hasta" GET "/accidentes?desde=2025-01-01&hasta=2024-01-01"
llamar 422 "GET accidentes origen inválido" GET "/accidentes?origen=OTRO"
llamar 422 "GET accidentes page_size=101" GET "/accidentes?page_size=101"

echo "== Simulados"
llamar 200 "GET predicciones" GET "/predicciones?fecha_objetivo=2026-11-02&horizonte=SEMANA"
contiene '"simulado":true'
for nivel in BAJO MODERADO ALTO MUY_ALTO; do contiene "\"nivel_prioridad\":\"$nivel\""; done
contiene '"en_top_k":true'
llamar 422 "GET predicciones horizonte inválido" GET "/predicciones?horizonte=ANUAL"
llamar 200 "GET modelo/estado" GET /modelo/estado
contiene '"desactualizado"'

echo "== Limpieza: el accidente de prueba queda eliminado (lógico)"
llamar 204 "DELETE accidente de prueba" DELETE "/accidentes/$ID?motivo=Limpieza%20de%20prueba"

echo
if [ "$fallos" -eq 0 ]; then echo "TODO OK"; else echo "$fallos FALLO(S)"; fi
[ "$fallos" -eq 0 ]
