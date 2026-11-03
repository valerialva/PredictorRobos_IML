#!/usr/bin/env bash
# Secuencia de pruebas de la API, repetible. Requiere `docker compose up -d` y el seed cargado
# (`docker compose exec api python -m app.seed`). Uso: scripts/prueba_api.sh [BASE_URL]
# Por defecto pasa por nginx (como el navegador): http://localhost:8080/api/v1
# Deja datos de prueba como eliminados/inactivos (borrado lógico); no toca los datos del seed.
# Inicia sesión con los 3 usuarios del seed: exporta SEED_PASSWORD (la contraseña con que se cargó el seed; R13: sin valor por defecto).
# Se ejecuta desde cualquier carpeta; usa `docker compose exec` solo para fabricar tokens vencidos.
set -u
cd "$(dirname "$0")/.."
BASE="${1:-http://localhost:8080/api/v1}"
PASS="${SEED_PASSWORD:?exporta SEED_PASSWORD (la contraseña con que se cargó el seed)}"
TMP=$(mktemp)
trap 'rm -f "$TMP"' EXIT
fallos=0
TOKEN=""  # Bearer que usa llamar(); vacío = sin sesión

# llamar ESPERADO DESCRIPCION METODO RUTA [JSON]
llamar() {
  local esperado=$1 desc=$2 metodo=$3 ruta=$4 datos=${5:-}
  local opts=(-s -o "$TMP" -w '%{http_code}' -X "$metodo" "$BASE$ruta")
  [ -n "$datos" ] && opts+=(-H 'Content-Type: application/json' -d "$datos")
  [ -n "$TOKEN" ] && opts+=(-H "Authorization: Bearer $TOKEN")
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
# token_de CORREO: inicia sesión y devuelve el JWT (vacío si falla)
token_de() {
  curl -s -X POST "$BASE/auth/login" -H 'Content-Type: application/json' \
    -d "{\"correo\":\"$1\",\"password\":\"$PASS\"}" | grep -o '"access_token":"[^"]*"' | cut -d'"' -f4
}

echo "== Autenticación: sin sesión todo es 401 (regresión de R1, docs/pendientes.md)"
llamar 401 "R1: GET accidentes?solo_eliminados sin token" GET "/accidentes?solo_eliminados=true"
llamar 401 "GET accidentes?incluir_eliminados sin token" GET "/accidentes?incluir_eliminados=true"
llamar 401 "GET accidentes sin token" GET /accidentes
llamar 401 "GET accidente sin token" GET /accidentes/1
llamar 401 "POST accidente sin token" POST /accidentes '{}'
llamar 401 "PATCH accidente sin token" PATCH /accidentes/1 '{"forma_accion":"CON_VIOLENCIA"}'
llamar 401 "DELETE accidente sin token" DELETE "/accidentes/1?motivo=Prueba%20sin%20token"
llamar 401 "POST restaurar sin token" POST /accidentes/1/restaurar
llamar 401 "GET historial sin token" GET /accidentes/1/historial
llamar 401 "GET colonias sin token" GET /colonias
llamar 401 "GET colonia sin token" GET /colonias/1
llamar 401 "POST colonia sin token" POST /colonias '{"nombre_oficial":"X"}'
llamar 401 "PATCH colonia sin token" PATCH /colonias/1 '{"activa":true}'
llamar 401 "DELETE colonia sin token" DELETE /colonias/1
llamar 401 "GET tipos-robo sin token" GET /tipos-robo
llamar 401 "GET riesgo/ranking sin token" GET /riesgo/ranking
llamar 401 "GET riesgo/mapa sin token" GET /riesgo/mapa
llamar 401 "GET riesgo/colonias sin token" GET /riesgo/colonias/1
llamar 401 "GET incidencia/series sin token" GET /incidencia/series
llamar 401 "GET modelos/activo sin token" GET /modelos/activo
llamar 401 "GET auth/me sin token" GET /auth/me
TOKEN="abc.def.ghi"; llamar 401 "token mal formado" GET /accidentes; TOKEN=""
# probar_token_falso DESCRIPCION CLAIMS CLAVE: JWT fabricado dentro del contenedor; se omite sin docker compose
probar_token_falso() {
  local falso
  falso=$(docker compose exec -T api python -c "import jwt,time; from app.seguridad import SECRETO; print(jwt.encode($2, $3, algorithm='HS256'))" 2>/dev/null | tr -d '\r')
  if [ -n "$falso" ]; then TOKEN=$falso; llamar 401 "token $1" GET /accidentes; TOKEN=""
  else echo "omitido token $1 (sin docker compose)"; fi
}
probar_token_falso vencido "{'sub':'3','exp':int(time.time())-60}" SECRETO
probar_token_falso "firmado con otra clave" "{'sub':'3','exp':int(time.time())+600}" "'x'*40"
llamar 401 "login con contraseña incorrecta" POST /auth/login '{"correo":"admin@ejemplo.mx","password":"incorrecta"}'
contiene "Correo o contraseña incorrectos"
llamar 401 "login con correo inexistente" POST /auth/login '{"correo":"nadie@ejemplo.mx","password":"incorrecta"}'
contiene "Correo o contraseña incorrectos"
llamar 422 "login con campo extra" POST /auth/login '{"correo":"admin@ejemplo.mx","password":"x","rol":"ADMIN_DATOS"}'
llamar 200 "login admin" POST /auth/login "{\"correo\":\"admin@ejemplo.mx\",\"password\":\"$PASS\"}"
contiene '"token_type":"bearer"'
contiene '"expires_in":1800'
! grep -q "hash_password" "$TMP" && echo "ok      la respuesta no incluye hash_password" || { echo "FALLA   hash_password en login"; fallos=$((fallos + 1)); }
TOKEN_MANDO=$(token_de mando@ejemplo.mx); TOKEN_ANALISTA=$(token_de analista@ejemplo.mx); TOKEN_ADMIN=$(token_de admin@ejemplo.mx)
if [ -z "$TOKEN_MANDO" ] || [ -z "$TOKEN_ANALISTA" ] || [ -z "$TOKEN_ADMIN" ]; then
  echo "FALLA no se pudo iniciar sesión con los usuarios del seed (¿SEED_PASSWORD? ¿se corrió el seed?)"; exit 1
fi
TOKEN=$TOKEN_ANALISTA; llamar 200 "GET auth/me (analista)" GET /auth/me; contiene '"rol":"ANALISTA"'
ID_ANALISTA=$(primero id_usuario)
TOKEN=$TOKEN_ADMIN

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
contiene "restáurelo antes de modificarlo"
llamar 409 "DELETE ya eliminado" DELETE "/accidentes/$ID?motivo=Registro%20duplicado"
llamar 200 "POST restaurar" POST "/accidentes/$ID/restaurar"
contiene '"eliminado":false'
llamar 200 "SC-002: PATCH tras restaurar" PATCH "/accidentes/$ID" '{"forma_accion":"SIN_VIOLENCIA"}'
contiene '"forma_accion":"SIN_VIOLENCIA"'
llamar 409 "POST restaurar vigente" POST "/accidentes/$ID/restaurar"
llamar 404 "POST restaurar inexistente" POST /accidentes/999999999/restaurar

echo "== SC-002 / RN4: no se restaura con colonia inactiva"
llamar 201 "RN4: POST colonia temporal" POST /colonias "{\"nombre_oficial\":\"Colonia RN4 $(date +%s)\",\"latitud\":21.12,\"longitud\":-101.68}"
ID_RN4=$(primero id_colonia)
llamar 201 "RN4: POST accidente en esa colonia" POST /accidentes "{\"fecha_hecho\":\"2024-10-01\",\"id_tipo_robo\":$ID_TIPO,\"id_colonia\":$ID_RN4,\"forma_accion\":\"SIN_VIOLENCIA\"}"
ID_A4=$(primero id_robo)
llamar 204 "RN4: DELETE accidente" DELETE "/accidentes/$ID_A4?motivo=Prueba%20RN4"
llamar 204 "RN4: DELETE colonia (baja lógica)" DELETE "/colonias/$ID_RN4"
llamar 409 "RN4: restaurar con colonia inactiva" POST "/accidentes/$ID_A4/restaurar"
contiene "reactive la colonia"
llamar 200 "RN4: GET sigue eliminado" GET "/accidentes/$ID_A4?incluir_eliminados=true"
contiene '"eliminado":true'
llamar 200 "RN4: reactivar colonia" PATCH "/colonias/$ID_RN4" '{"activa":true}'
llamar 200 "RN4: restaurar con colonia activa" POST "/accidentes/$ID_A4/restaurar"
llamar 204 "RN4: limpieza accidente" DELETE "/accidentes/$ID_A4?motivo=Limpieza%20de%20prueba"
llamar 204 "RN4: limpieza colonia" DELETE "/colonias/$ID_RN4"

echo "== Historial (RN2): CREAR, MODIFICAR x2, ELIMINAR, RESTAURAR = 5 filas"
llamar 200 "GET historial" GET "/accidentes/$ID/historial"
for accion in CREAR MODIFICAR ELIMINAR RESTAURAR; do contiene "\"accion\":\"$accion\""; done
contiene "Registro duplicado"
N=$(grep -o '"accion"' "$TMP" | wc -l | tr -d ' ')
[ "$N" = 5 ] && echo "ok      5 filas de historial" || { echo "FALLA   historial con $N filas"; fallos=$((fallos + 1)); }
llamar 404 "GET historial inexistente" GET /accidentes/999999999/historial

echo "== Listado"
llamar 200 "GET accidentes (defecto: vigentes)" GET /accidentes
contiene '"items"'
llamar 200 "GET accidentes con filtros" GET "/accidentes?desde=2020-01-01&hasta=2030-01-01&id_colonia=$ID_COL&id_tipo_robo=$ID_TIPO&origen=ENCUESTA&estado_colonia=VALIDADA&orden=asc&page=1&page_size=5"
llamar 200 "GET accidentes incluir_eliminados" GET "/accidentes?incluir_eliminados=true"
llamar 422 "GET accidentes desde > hasta" GET "/accidentes?desde=2025-01-01&hasta=2024-01-01"
llamar 422 "GET accidentes origen inválido" GET "/accidentes?origen=OTRO"
llamar 422 "GET accidentes page_size=101" GET "/accidentes?page_size=101"

echo "== Riesgo e incidencia (SC-005; el detalle con predicciones sintéticas está en scripts/prueba_riesgo.sh)"
llamar 404 "GET predicciones: el endpoint simulado ya no existe" GET "/predicciones?horizonte=SEMANA"
llamar 404 "GET modelo/estado: el endpoint simulado ya no existe" GET /modelo/estado
llamar 422 "GET riesgo/ranking granularidad inválida" GET "/riesgo/ranking?granularidad=anual"
llamar 200 "GET incidencia/series de la ciudad" GET "/incidencia/series?granularidad=mes"
contiene '"serie"'
llamar 422 "GET incidencia/series granularidad inválida" GET "/incidencia/series?granularidad=anio"

echo "== Roles: MANDO solo consulta"
TOKEN=$TOKEN_MANDO
llamar 200 "MANDO: GET accidentes" GET /accidentes
llamar 200 "MANDO: GET colonias" GET /colonias
llamar 200 "MANDO: GET tipos-robo" GET /tipos-robo
llamar 200 "MANDO: GET incidencia/series" GET "/incidencia/series?granularidad=mes"
llamar 403 "MANDO: POST accidente" POST /accidentes "{$OK}"
llamar 403 "MANDO: PATCH accidente" PATCH "/accidentes/$ID" '{"forma_accion":"SIN_VIOLENCIA"}'
llamar 403 "MANDO: DELETE accidente" DELETE "/accidentes/$ID?motivo=Prueba%20de%20rol"
llamar 403 "MANDO: POST restaurar" POST "/accidentes/$ID/restaurar"
llamar 403 "MANDO: GET historial" GET "/accidentes/$ID/historial"
llamar 403 "MANDO: solo_eliminados" GET "/accidentes?solo_eliminados=true"
llamar 403 "MANDO: incluir_eliminados" GET "/accidentes?incluir_eliminados=true"
llamar 403 "MANDO: detalle con incluir_eliminados" GET "/accidentes/$ID?incluir_eliminados=true"
llamar 403 "MANDO: POST colonia" POST /colonias '{"nombre_oficial":"Prueba de rol"}'
llamar 403 "MANDO: DELETE sin motivo (403 antes que 422)" DELETE "/accidentes/$ID"

echo "== Roles: ANALISTA consulta, crea, modifica y ve historial; no elimina"
TOKEN=$TOKEN_ANALISTA
llamar 201 "ANALISTA: POST accidente" POST /accidentes "{$OK}"
ID_ANALISTA_ROBO=$(primero id_robo)
llamar 200 "ANALISTA: PATCH accidente" PATCH "/accidentes/$ID_ANALISTA_ROBO" '{"forma_accion":"CON_VIOLENCIA"}'
llamar 200 "ANALISTA: GET historial" GET "/accidentes/$ID_ANALISTA_ROBO/historial"
contiene "\"id_usuario\":$ID_ANALISTA"  # el historial atribuye la acción a quien inició sesión, no al admin fijo
! grep -q '"id_usuario":3' "$TMP" && echo "ok      el historial no se atribuye al admin" || { echo "FALLA   historial atribuido al admin"; fallos=$((fallos + 1)); }
llamar 403 "ANALISTA: DELETE accidente" DELETE "/accidentes/$ID_ANALISTA_ROBO?motivo=Prueba%20de%20rol"
llamar 403 "ANALISTA: POST restaurar" POST "/accidentes/$ID_ANALISTA_ROBO/restaurar"
llamar 403 "ANALISTA: solo_eliminados" GET "/accidentes?solo_eliminados=true"
llamar 403 "ANALISTA: incluir_eliminados" GET "/accidentes?incluir_eliminados=true"
llamar 403 "ANALISTA: POST colonia" POST /colonias '{"nombre_oficial":"Prueba de rol"}'

echo "== Roles: ADMIN_DATOS además ve eliminados y elimina"
TOKEN=$TOKEN_ADMIN
llamar 200 "ADMIN: solo_eliminados" GET "/accidentes?solo_eliminados=true&page_size=5"
llamar 200 "ADMIN: GET historial del registro del analista" GET "/accidentes/$ID_ANALISTA_ROBO/historial"
llamar 204 "ADMIN: DELETE registro del analista" DELETE "/accidentes/$ID_ANALISTA_ROBO?motivo=Limpieza%20de%20prueba"

echo "== SC-001: marca requiere_verificacion (informativa; docs/solicitudes_cambio.md)"
TOKEN=$TOKEN_ANALISTA
llamar 201 "SC-001: POST sin el campo nace en false" POST /accidentes "{$OK}"
contiene '"requiere_verificacion":false'
ID_SC_FALSE=$(primero id_robo)
llamar 201 "SC-001: POST con requiere_verificacion=true" POST /accidentes "{$OK,\"requiere_verificacion\":true}"
contiene '"requiere_verificacion":true'
ID_SC=$(primero id_robo)
[ -n "$ID_SC" ] && echo "ok      se creó el accidente marcado (#$ID_SC)" || { echo "FALLA   no se creó el accidente marcado"; fallos=$((fallos + 1)); }
llamar 422 "SC-001: POST con valor no booleano" POST /accidentes "{$OK,\"requiere_verificacion\":\"talvez\"}"
llamar 200 "SC-001: GET detalle" GET "/accidentes/$ID_SC"
contiene '"requiere_verificacion":true'
llamar 200 "SC-001: PATCH solo la marca a false" PATCH "/accidentes/$ID_SC" '{"requiere_verificacion":false}'
contiene '"requiere_verificacion":false'
llamar 200 "SC-001: PATCH la marca a true" PATCH "/accidentes/$ID_SC" '{"requiere_verificacion":true}'
contiene '"requiere_verificacion":true'
llamar 422 "SC-001: PATCH con null" PATCH "/accidentes/$ID_SC" '{"requiere_verificacion":null}'
llamar 200 "SC-001: GET historial con la marca" GET "/accidentes/$ID_SC/historial"
contiene '"requiere_verificacion":true'
contiene '"requiere_verificacion":false'
llamar 200 "SC-001: filtro =true" GET "/accidentes?requiere_verificacion=true&page_size=100"
contiene "\"id_robo\":$ID_SC,"
contiene '"requiere_verificacion":true'
! grep -q '"requiere_verificacion":false' "$TMP" && echo "ok      el filtro =true no trae no marcados" || { echo "FALLA   el filtro =true trae no marcados"; fallos=$((fallos + 1)); }
llamar 200 "SC-001: filtro =false" GET "/accidentes?requiere_verificacion=false&page_size=100"
[ -n "$ID_SC" ] && ! grep -q "\"id_robo\":$ID_SC," "$TMP" && echo "ok      el filtro =false excluye el marcado" || { echo "FALLA   el filtro =false trae el marcado"; fallos=$((fallos + 1)); }
! grep -q '"requiere_verificacion":true' "$TMP" && echo "ok      el filtro =false no trae marcados" || { echo "FALLA   el filtro =false trae marcados"; fallos=$((fallos + 1)); }
llamar 422 "SC-001: filtro con valor inválido" GET "/accidentes?requiere_verificacion=abc"
llamar 200 "SC-001: total sin filtro" GET "/accidentes?page_size=1"; T_TODOS=$(primero total)
llamar 200 "SC-001: total marcados" GET "/accidentes?requiere_verificacion=true&page_size=1"; T_SI=$(primero total)
llamar 200 "SC-001: total no marcados" GET "/accidentes?requiere_verificacion=false&page_size=1"; T_NO=$(primero total)
[ -n "$T_SI" ] && [ -n "$T_NO" ] && [ "$((T_SI + T_NO))" = "$T_TODOS" ] && echo "ok      marcados + no marcados = total ($T_TODOS)" || { echo "FALLA   $T_SI + $T_NO != $T_TODOS"; fallos=$((fallos + 1)); }
TOKEN=$TOKEN_MANDO
llamar 200 "SC-001: MANDO puede filtrar" GET "/accidentes?requiere_verificacion=true"
contiene '"requiere_verificacion":true'
llamar 403 "SC-001: MANDO no puede marcar" PATCH "/accidentes/$ID_SC" '{"requiere_verificacion":false}'
TOKEN=$TOKEN_ADMIN
llamar 200 "SC-001: ADMIN solo_eliminados trae el campo" GET "/accidentes?solo_eliminados=true&page_size=1"
contiene '"requiere_verificacion"'
SQL_VISTA=$(docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tA -c "SELECT count(*) FROM v_accidentes_activos WHERE requiere_verificacion IS NOT NULL"' 2>&1 | tr -d '\r')
if docker compose exec -T db true >/dev/null 2>&1; then
  case "$SQL_VISTA" in ''|*[!0-9]*) echo "FALLA   la vista no expone requiere_verificacion: $SQL_VISTA"; fallos=$((fallos + 1));; *) echo "ok      la vista expone requiere_verificacion ($SQL_VISTA filas)";; esac
else echo "omitido consulta a la vista (sin docker compose)"; fi
for i in "$ID_SC" "$ID_SC_FALSE"; do llamar 204 "SC-001: limpieza #$i" DELETE "/accidentes/$i?motivo=Limpieza%20de%20prueba"; done

echo "== Limpieza: el accidente de prueba queda eliminado (lógico)"
llamar 204 "DELETE accidente de prueba" DELETE "/accidentes/$ID?motivo=Limpieza%20de%20prueba"

echo "== SC-007 R10: «fecha futura» con la fecha de México (pruebas unitarias con reloj fijo a las 20:00 locales)"
if docker compose exec -T api true >/dev/null 2>&1; then
  if docker compose exec -T api python -m unittest app.tests.test_fecha >"$TMP" 2>&1; then echo "ok      unittest app.tests.test_fecha"
  else echo "FALLA   unittest app.tests.test_fecha:"; cat "$TMP"; fallos=$((fallos + 1)); fi
else echo "omitido unittest de fecha (sin docker compose)"; fi

echo "== SC-007 R13: el seed exige SEED_PASSWORD (sin valor por defecto)"
if docker compose exec -T api true >/dev/null 2>&1; then
  for valor in "" "corta" "dev-cambiar"; do
    if docker compose exec -T -e SEED_PASSWORD="$valor" api python -m app.seed >"$TMP" 2>&1; then
      echo "FALLA   el seed aceptó SEED_PASSWORD='$valor'"; fallos=$((fallos + 1))
    else echo "ok      el seed rechaza SEED_PASSWORD='$valor'"; fi
  done
else echo "omitido pruebas del seed (sin docker compose)"; fi

echo "== SC-007 R13: cambio de contraseña (analista; al final queda la contraseña original)"
NUEVA="Nueva-${RANDOM}-clave-prueba"
TOKEN=""; llamar 401 "cambiar-password sin sesión" POST /auth/cambiar-password '{"password_actual":"x","password_nueva":"yyyyyyyy"}'
TOKEN=$TOKEN_ANALISTA
llamar 422 "cambiar-password con la actual incorrecta" POST /auth/cambiar-password "{\"password_actual\":\"incorrecta\",\"password_nueva\":\"$NUEVA\"}"
llamar 422 "cambiar-password con nueva demasiado corta" POST /auth/cambiar-password "{\"password_actual\":\"$PASS\",\"password_nueva\":\"corta\"}"
llamar 422 "cambiar-password con nueva igual a la actual" POST /auth/cambiar-password "{\"password_actual\":\"$PASS\",\"password_nueva\":\"$PASS\"}"
llamar 204 "cambiar-password analista" POST /auth/cambiar-password "{\"password_actual\":\"$PASS\",\"password_nueva\":\"$NUEVA\"}"
llamar 401 "el token anterior queda revocado tras cambiar la contraseña" GET /auth/me
llamar 401 "login con la contraseña vieja" POST /auth/login "{\"correo\":\"analista@ejemplo.mx\",\"password\":\"$PASS\"}"
TOKEN=""; llamar 200 "login con la contraseña nueva" POST /auth/login "{\"correo\":\"analista@ejemplo.mx\",\"password\":\"$NUEVA\"}"
TOKEN=$(grep -o '"access_token":"[^"]*"' "$TMP" | cut -d'"' -f4)
llamar 204 "restaurar la contraseña original" POST /auth/cambiar-password "{\"password_actual\":\"$NUEVA\",\"password_nueva\":\"$PASS\"}"
TOKEN=""; llamar 200 "login con la contraseña original" POST /auth/login "{\"correo\":\"analista@ejemplo.mx\",\"password\":\"$PASS\"}"

echo "== SC-007 R14: cerrar sesión revoca el token (POST /auth/logout)"
T1=$(token_de mando@ejemplo.mx)
TOKEN=$T1; llamar 200 "GET auth/me antes de cerrar sesión" GET /auth/me
llamar 204 "POST auth/logout" POST /auth/logout
llamar 401 "el token cerrado ya no sirve (antes de la corrección seguía dando 200)" GET /auth/me
llamar 401 "el token cerrado no sirve en otras rutas" GET /colonias
TOKEN=""; llamar 401 "logout sin sesión" POST /auth/logout
T2=$(token_de mando@ejemplo.mx); TOKEN=$T2; llamar 200 "un login nuevo tras cerrar sesión sí sirve" GET /auth/me
TOKEN=$T2; llamar 204 "logout del token nuevo" POST /auth/logout; TOKEN=""
TOKEN=$TOKEN_ADMIN; llamar 200 "los demás usuarios no se ven afectados" GET /auth/me; TOKEN=""

echo "== SC-007 R12: límite de intentos de login (429) y registro en bitacora_auditoria"
# Va al final a propósito: el límite cuenta por IP (aquí todas las pruebas comparten la de nginx) y 5 fallos en un minuto bloquean los logins siguientes.
CODIGOS=""
for _ in $(seq 1 12); do
  CODIGOS="$CODIGOS $(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/auth/login" -H 'Content-Type: application/json' -d '{"correo":"admin@ejemplo.mx","password":"incorrecta"}')"
done
echo "        códigos:$CODIGOS"
n401=$(echo "$CODIGOS" | tr ' ' '\n' | grep -c '^401$'); n429=$(echo "$CODIGOS" | tr ' ' '\n' | grep -c '^429$')
if [ "$n401" -le 5 ] && [ "$n429" -ge 6 ]; then echo "ok      máximo 5 fallos y 429 después ($n401 x 401, $n429 x 429)"
else echo "FALLA   se esperaban a lo más 5 x 401 y 429 desde el sexto; obtenido $n401 x 401, $n429 x 429"; fallos=$((fallos + 1)); fi
TOKEN=""; llamar 429 "con el límite activo, ni la contraseña correcta entra" POST /auth/login "{\"correo\":\"admin@ejemplo.mx\",\"password\":\"$PASS\"}"
contiene "Demasiados intentos"
if docker compose exec -T db true >/dev/null 2>&1; then
  REG=$(docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tA -c "SELECT count(*) FROM bitacora_auditoria WHERE accion LIKE '"'"'%FALLID%'"'"' AND ocurrido_en > now() - interval '"'"'2 minutes'"'"'"' 2>&1 | tr -d '\r')
  case "$REG" in ''|*[!0-9]*) echo "FALLA   no se pudo leer bitacora_auditoria: $REG"; fallos=$((fallos + 1));;
    *) if [ "$REG" -ge 5 ]; then echo "ok      bitacora_auditoria registra los intentos fallidos ($REG)"; else echo "FALLA   bitacora_auditoria registra $REG intentos fallidos (se esperaban >= 5)"; fallos=$((fallos + 1)); fi;; esac
else echo "omitido consulta a bitacora_auditoria (sin docker compose)"; fi
echo "        esperando 62 s a que venza la ventana del límite..."; sleep 62
llamar 200 "pasada la ventana, el login vuelve a funcionar" POST /auth/login "{\"correo\":\"admin@ejemplo.mx\",\"password\":\"$PASS\"}"

echo
if [ "$fallos" -eq 0 ]; then echo "TODO OK"; else echo "$fallos FALLO(S)"; fi
[ "$fallos" -eq 0 ]
