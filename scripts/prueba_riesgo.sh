#!/usr/bin/env bash
# Pruebas de los endpoints de riesgo (SC-005) con predicciones sintéticas en una base de prueba, repetibles.
# Crea la base riesgo_robos_test (la borra si existe), levanta la API de prueba (perfil `test`, puerto 8001), carga el seed y
# scripts/datos_prueba_riesgo.sql, y prueba contra http://localhost:8001/v1. No toca la base real.
# Requiere `docker compose up -d db` (la base) y JWT_SECRET / PIPELINE_ML_PASSWORD en .env. Uso: scripts/prueba_riesgo.sh
set -u
cd "$(dirname "$0")/.."
BASE="${1:-http://localhost:8001/v1}"
PASS="${SEED_PASSWORD:?exporta SEED_PASSWORD (el seed de la base de prueba la exige; R13)}"
TMP=$(mktemp)
trap 'rm -f "$TMP"' EXIT
fallos=0
TOKEN=""

llamar() {  # llamar ESPERADO DESCRIPCION METODO RUTA [JSON]
  local esperado=$1 desc=$2 metodo=$3 ruta=$4 datos=${5:-}
  local opts=(-s -o "$TMP" -w '%{http_code}' -X "$metodo" "$BASE$ruta")
  [ -n "$datos" ] && opts+=(-H 'Content-Type: application/json' -d "$datos")
  [ -n "$TOKEN" ] && opts+=(-H "Authorization: Bearer $TOKEN")
  CODIGO=$(curl "${opts[@]}")
  if [ "$CODIGO" = "$esperado" ]; then echo "ok    $desc ($CODIGO)"
  else echo "FALLA $desc: esperado $esperado, obtenido $CODIGO"; cat "$TMP"; echo; fallos=$((fallos + 1)); fi
}
subir() {  # subir ESPERADO DESCRIPCION ARCHIVO [CONTENT_TYPE] [RUTA]: POST de un archivo crudo (importación CSV)
  local esperado=$1 desc=$2 archivo=$3 tipo=${4:-text/csv} ruta=${5:-/accidentes/importar-csv?nombre_archivo=prueba.csv}
  local opts=(-s -o "$TMP" -w '%{http_code}' -X POST "$BASE$ruta" -H "Content-Type: $tipo" --data-binary "@$archivo")
  [ -n "$TOKEN" ] && opts+=(-H "Authorization: Bearer $TOKEN")
  CODIGO=$(curl "${opts[@]}")
  if [ "$CODIGO" = "$esperado" ]; then echo "ok    $desc ($CODIGO)"
  else echo "FALLA $desc: esperado $esperado, obtenido $CODIGO"; cat "$TMP"; echo; fallos=$((fallos + 1)); fi
}
contiene() {  # la última respuesta debe incluir el texto
  if grep -qF -- "$1" "$TMP"; then echo "ok      contiene $1"; else echo "FALLA   falta $1 en:"; cat "$TMP"; echo; fallos=$((fallos + 1)); fi
}
no_contiene() {
  if grep -qiF -- "$1" "$TMP"; then echo "FALLA   no debe contener $1 en:"; cat "$TMP"; echo; fallos=$((fallos + 1)); else echo "ok      no contiene $1"; fi
}
veces() {  # veces TEXTO N: el texto aparece N veces en la última respuesta
  local n; n=$(grep -oF -- "$1" "$TMP" | wc -l | tr -d ' ')
  if [ "$n" = "$2" ]; then echo "ok      $1 aparece $2 veces"; else echo "FALLA   $1 aparece $n veces, esperado $2"; cat "$TMP"; echo; fallos=$((fallos + 1)); fi
}
token_de() {
  curl -s -X POST "$BASE/auth/login" -H 'Content-Type: application/json' -d "{\"correo\":\"$1\",\"password\":\"$PASS\"}" | grep -o '"access_token":"[^"]*"' | cut -d'"' -f4
}
sql() { docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d riesgo_robos_test -tA -v ON_ERROR_STOP=1 -c "$0"' "$1" 2>&1; }
bandera() {  # bandera GRANULARIDAD: datos_modificados_desde_entrenamiento de ese modelo en la última respuesta (True o False)
  python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); print([m["datos_modificados_desde_entrenamiento"] for m in d["modelos"] if m["granularidad"] == sys.argv[2]][0])' "$TMP" "$1"
}
reiniciar_entrenamiento() { sql "UPDATE version_modelo SET entrenado_en = now() WHERE es_activa" >/dev/null; }

echo "== Preparación: base de prueba, API de prueba, seed y predicciones sintéticas"
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d postgres -q -c "DROP DATABASE IF EXISTS riesgo_robos_test WITH (FORCE)" -c "CREATE DATABASE riesgo_robos_test"' || exit 1
docker compose --profile test up -d --force-recreate api_test >/dev/null 2>&1
for _ in $(seq 1 60); do curl -sf http://localhost:8001/health >/dev/null && break; sleep 1; done
docker compose --profile test exec -T api_test python -m app.seed >/dev/null 2>&1
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d riesgo_robos_test -q -v ON_ERROR_STOP=1' < scripts/datos_prueba_riesgo.sql || exit 1
A=$(sql "SELECT id_colonia FROM colonia WHERE nombre_oficial = 'Colonia Prueba A'")
B=$(sql "SELECT id_colonia FROM colonia WHERE nombre_oficial = 'Colonia Prueba B'")
G=$(sql "SELECT id_colonia FROM colonia WHERE nombre_oficial = 'Colonia Prueba G'")
TIPO=$(sql "SELECT id_tipo_robo FROM tipo_robo WHERE clave = 'CASA_HABITACION'")
TOKEN=$(token_de analista@ejemplo.mx)
[ -n "$TOKEN" ] || { echo "FALLA: no se pudo iniciar sesión en la API de prueba"; exit 1; }

echo "== Sin sesión: 401 en los endpoints nuevos"
TOKEN_ANALISTA=$TOKEN; TOKEN=""
for ruta in /modelos/activo /riesgo/ranking /riesgo/resumen /riesgo/mapa "/riesgo/colonias/$A" /incidencia/series; do llamar 401 "GET $ruta sin token" GET "$ruta"; done
TOKEN=$TOKEN_ANALISTA

echo "== Sin modelo activo"
llamar 404 "GET /modelos/activo" GET /modelos/activo; contiene "No hay un modelo activo"
llamar 404 "GET /riesgo/ranking" GET "/riesgo/ranking?granularidad=dia"; contiene "No hay un modelo activo"
llamar 404 "GET /riesgo/mapa" GET "/riesgo/mapa?granularidad=dia"
llamar 404 "GET /riesgo/resumen" GET "/riesgo/resumen?granularidad=dia"; contiene "No hay un modelo activo"
llamar 404 "GET /riesgo/colonias/{id}" GET "/riesgo/colonias/$A?granularidad=dia"
llamar 200 "GET /incidencia/series sigue respondiendo" GET "/incidencia/series?id_colonia=$A&granularidad=mes&desde=2026-01-01&hasta=2026-02-28"; contiene '"periodo":"2026-01"'

echo "== Los endpoints simulados ya no existen"
llamar 404 "GET /predicciones" GET /predicciones
llamar 404 "GET /modelo/estado" GET /modelo/estado

echo "== Con el modelo de día activo"
sql "UPDATE version_modelo SET es_activa = true WHERE version = 'dia-prueba'" >/dev/null
llamar 200 "GET /modelos/activo" GET /modelos/activo
contiene '"granularidad":"dia"'; contiene '"modelo":"BASELINE_PROMEDIO"'; contiene '"version":"dia-prueba"'; contiene '"fecha_corte_datos":"2026-01-31"'
contiene '"datos_modificados_desde_entrenamiento":false'; contiene '"desde":"2026-02-01"'; contiene '"hasta":"2026-02-05"'
contiene '"entrenado_en"'; contiene '"metricas_prueba"'; contiene '"metricas_validacion"'; contiene '"advertencias"'; contiene 'subregistro'
no_contiene "hiperparametros"; no_contiene "variables_usadas"
llamar 200 "con solo el modelo de día activo, /modelos/activo trae ese" GET /modelos/activo; no_contiene '"granularidad":"semana"'
llamar 200 "GET /riesgo/ranking sin granularidad usa dia" GET "/riesgo/ranking"; contiene '"granularidad":"dia"'; contiene '"fecha_objetivo":"2026-02-05"'
llamar 200 "GET /riesgo/mapa sin granularidad usa dia" GET "/riesgo/mapa"; contiene '"granularidad":"dia"'
llamar 200 "GET /riesgo/colonias/{A} sin granularidad usa dia" GET "/riesgo/colonias/$A"; contiene '"granularidad":"dia"'
llamar 200 "GET /riesgo/ranking (fecha por defecto: la más reciente)" GET "/riesgo/ranking?granularidad=dia"
contiene '"fecha_objetivo":"2026-02-05"'; contiene '"colonia":"Colonia Prueba A"'; contiene '"posicion_ranking":1'; contiene '"nivel_prioridad":"MUY_ALTO"'; contiene '"total":6'; veces '"id_colonia"' 6
llamar 200 "GET /riesgo/ranking?top_k=2" GET "/riesgo/ranking?granularidad=dia&top_k=2"; veces '"id_colonia"' 2; contiene '"total":6'
echo "-- /riesgo/resumen (SC-009 L2): conteo por nivel, promedio, top 5 y cambio contra el periodo anterior"
llamar 200 "GET /riesgo/resumen" GET "/riesgo/resumen?granularidad=dia"
contiene '"granularidad":"dia"'; contiene '"fecha_objetivo":"2026-02-05"'; contiene '"modelo":"BASELINE_PROMEDIO"'; contiene '"version":"dia-prueba"'
contiene '"total":6'; contiene '"promedio":47.0'; contiene '"cambio_promedio":1.7'
contiene '"MUY_ALTO":2'; contiene '"ALTO":1'; contiene '"MODERADO":1'; contiene '"BAJO":2'
veces '"id_colonia"' 5; contiene '"colonia":"Colonia Prueba A"'; no_contiene "Colonia Prueba F"; contiene '"posicion_ranking":1'
for prohibido in calle id_robo id_lote fila_origen eliminado domicilio hiperparametros; do no_contiene "$prohibido"; done
llamar 200 "resumen de una fecha" GET "/riesgo/resumen?granularidad=dia&fecha_objetivo=2026-02-03"; contiene '"fecha_objetivo":"2026-02-03"'; contiene '"promedio":45.3'
llamar 200 "resumen de la primera fecha: sin periodo anterior" GET "/riesgo/resumen?granularidad=dia&fecha_objetivo=2026-02-01"; contiene '"cambio_promedio":null'
llamar 404 "resumen sin predicciones ese día" GET "/riesgo/resumen?granularidad=dia&fecha_objetivo=2026-03-01"; contiene "2026-03-01"
llamar 404 "resumen de la granularidad sin modelo" GET "/riesgo/resumen?granularidad=semana"
llamar 422 "resumen: granularidad inválida" GET "/riesgo/resumen?granularidad=mes"
llamar 422 "resumen: pasos fuera de rango" GET "/riesgo/resumen?granularidad=dia&pasos=71"
llamar 404 "resumen: sin predicciones a 2 pasos" GET "/riesgo/resumen?granularidad=dia&pasos=2"
llamar 200 "GET /riesgo/ranking de una fecha" GET "/riesgo/ranking?granularidad=dia&fecha_objetivo=2026-02-03"; contiene '"score_riesgo":90'
llamar 404 "GET /riesgo/ranking sin predicciones ese día" GET "/riesgo/ranking?granularidad=dia&fecha_objetivo=2026-03-01"; contiene "2026-03-01"; contiene "2026-02-01"; contiene "2026-02-05"
llamar 404 "GET /riesgo/ranking de la granularidad sin modelo" GET "/riesgo/ranking?granularidad=semana"; contiene "semana"
llamar 422 "ranking: fecha inválida" GET "/riesgo/ranking?granularidad=dia&fecha_objetivo=no-es-fecha"
llamar 422 "ranking: top_k = 0" GET "/riesgo/ranking?granularidad=dia&top_k=0"
llamar 422 "ranking: granularidad inválida (mes no es de riesgo)" GET "/riesgo/ranking?granularidad=mes"
llamar 200 "GET /riesgo/mapa" GET "/riesgo/mapa?granularidad=dia"
veces '"id_colonia"' 5; no_contiene "Colonia Prueba F"; contiene '"latitud":21.13'; contiene '"longitud":-101.68'; contiene '"nivel_prioridad"'
llamar 200 "GET /riesgo/colonias/{A}" GET "/riesgo/colonias/$A?granularidad=dia"
contiene '"colonia":"Colonia Prueba A"'; contiene '"score_riesgo":100'; contiene '"cambio_indice":10'; contiene '"tendencia":"SUBE"'; contiene '"posicion_ranking":1'; contiene '"variables_influyentes"'
llamar 200 "GET /riesgo/colonias/{B}" GET "/riesgo/colonias/$B?granularidad=dia"; contiene '"tendencia":"IGUAL"'; contiene '"cambio_indice":0'
llamar 404 "GET /riesgo/colonias/{G}: sin predicciones" GET "/riesgo/colonias/$G?granularidad=dia"
llamar 404 "GET /riesgo/colonias/999999: no existe" GET "/riesgo/colonias/999999?granularidad=dia"
echo "-- Lo que no se expone"
for ruta in "/riesgo/ranking?granularidad=dia" "/riesgo/mapa?granularidad=dia" "/riesgo/colonias/$A?granularidad=dia" "/incidencia/series?id_colonia=$A" /modelos/activo; do
  llamar 200 "GET $ruta" GET "$ruta"; for prohibido in calle id_robo id_lote fila_origen eliminado domicilio; do no_contiene "$prohibido"; done
done
echo "-- Series históricas reales (solo vigentes, agregadas)"
llamar 200 "series por mes de A" GET "/incidencia/series?id_colonia=$A&granularidad=mes&desde=2026-01-01&hasta=2026-02-28"
contiene '"periodo":"2026-01","conteo":2'; contiene '"periodo":"2026-02","conteo":1'   # el eliminado de enero no cuenta
llamar 200 "series con tipo de robo" GET "/incidencia/series?id_colonia=$A&tipo_robo=CASA_HABITACION&granularidad=mes&desde=2026-01-01&hasta=2026-02-28"
contiene '"periodo":"2026-01","conteo":1'; contiene '"periodo":"2026-02","conteo":1'
llamar 200 "series: los meses sin robos salen con 0" GET "/incidencia/series?id_colonia=$A&granularidad=mes&desde=2025-12-01&hasta=2026-01-31"; contiene '"periodo":"2025-12","conteo":0'
llamar 200 "series por día" GET "/incidencia/series?id_colonia=$A&granularidad=dia&desde=2026-01-08&hasta=2026-01-12"; contiene '"periodo":"2026-01-10","conteo":1'
llamar 200 "series por semana (el lunes)" GET "/incidencia/series?id_colonia=$A&granularidad=semana&desde=2026-01-05&hasta=2026-01-18"; contiene '"periodo":"2026-01-05","conteo":1'
llamar 200 "series de toda la ciudad" GET "/incidencia/series?granularidad=mes&desde=2026-02-01&hasta=2026-02-28"; contiene '"periodo":"2026-02","conteo":2'
llamar 200 "series sin fechas (valores por defecto)" GET "/incidencia/series?granularidad=mes"
llamar 200 "resumen de incidencia (ciudad, 30 días)" GET "/incidencia/resumen"; contiene '"por_dia_semana"'
llamar 200 "resumen de incidencia de la colonia A" GET "/incidencia/resumen?id_colonia=$A&dias=365"; contiene '"posicion"'
llamar 422 "resumen: dias=0 se rechaza" GET "/incidencia/resumen?dias=0"
llamar 404 "resumen: colonia inexistente" GET "/incidencia/resumen?id_colonia=999999"
llamar 422 "series: granularidad inválida" GET "/incidencia/series?granularidad=ANIO"
llamar 422 "series: desde posterior a hasta" GET "/incidencia/series?desde=2026-03-01&hasta=2026-01-01"
llamar 422 "series: tipo de robo desconocido" GET "/incidencia/series?tipo_robo=NO_EXISTE"
llamar 404 "series: colonia que no existe" GET "/incidencia/series?id_colonia=999999"
TOKEN=$(token_de mando@ejemplo.mx); llamar 200 "MANDO consulta el ranking" GET "/riesgo/ranking?granularidad=dia"; TOKEN=$TOKEN_ANALISTA

echo "== datos_modificados_desde_entrenamiento: alta, modificación, eliminación, restauración y carga de lote"
reiniciar_entrenamiento; llamar 200 "reinicio: sin cambios" GET /modelos/activo; contiene '"datos_modificados_desde_entrenamiento":false'
llamar 201 "alta de un accidente" POST /accidentes "{\"fecha_hecho\":\"2026-02-02\",\"id_tipo_robo\":$TIPO,\"id_colonia\":$A,\"forma_accion\":\"SIN_VIOLENCIA\"}"
ID=$(grep -o '"id_robo":[0-9]*' "$TMP" | head -1 | cut -d: -f2)
llamar 200 "tras el alta" GET /modelos/activo; contiene '"datos_modificados_desde_entrenamiento":true'
reiniciar_entrenamiento; llamar 200 "modificación" PATCH "/accidentes/$ID" '{"forma_accion":"CON_VIOLENCIA"}'
llamar 200 "tras la modificación" GET /modelos/activo; contiene '"datos_modificados_desde_entrenamiento":true'
TOKEN=$(token_de admin@ejemplo.mx)
reiniciar_entrenamiento; llamar 204 "eliminación" DELETE "/accidentes/$ID?motivo=Prueba%20de%20SC-005"
llamar 200 "tras la eliminación" GET /modelos/activo; contiene '"datos_modificados_desde_entrenamiento":true'
reiniciar_entrenamiento; llamar 200 "restauración" POST "/accidentes/$ID/restaurar"
llamar 200 "tras la restauración" GET /modelos/activo; contiene '"datos_modificados_desde_entrenamiento":true'
reiniciar_entrenamiento; llamar 200 "otra vez sin cambios" GET /modelos/activo; contiene '"datos_modificados_desde_entrenamiento":false'
sql "INSERT INTO lote_carga (id_usuario, tipo_carga, nombre_archivo, hash_archivo, registros_leidos, registros_validos, registros_excluidos, estado, cargado_en)
     SELECT id_usuario, 'FISCALIA', 'lote-prueba.csv', repeat('b', 64), 1, 1, 0, 'PROCESADO', now() + interval '1 second' FROM usuario WHERE correo = 'admin@ejemplo.mx'" >/dev/null
llamar 200 "tras una carga de lote" GET /modelos/activo; contiene '"datos_modificados_desde_entrenamiento":true'
TOKEN=$TOKEN_ANALISTA

echo "== Una versión activa por granularidad"
sql "UPDATE version_modelo SET es_activa = true WHERE version = 'semana-prueba'" >/dev/null
llamar 200 "modelos activos: día y semana" GET /modelos/activo; contiene '"granularidad":"dia"'; contiene '"granularidad":"semana"'
# cada modelo trae su propia bandera: la de día queda en true (hubo un lote después) y la de semana en false (entrenada "después")
sql "UPDATE version_modelo SET entrenado_en = now() + interval '1 hour' WHERE version = 'semana-prueba'" >/dev/null
llamar 200 "cada modelo con su propia bandera de datos modificados" GET /modelos/activo
[ "$(bandera dia)" = "True" ] && echo "ok      día: datos modificados" || { echo "FALLA   día debería tener datos modificados"; fallos=$((fallos + 1)); }
[ "$(bandera semana)" = "False" ] && echo "ok      semana: sin datos modificados" || { echo "FALLA   semana no debería tener datos modificados"; fallos=$((fallos + 1)); }
llamar 200 "ranking de la semana (fecha por defecto)" GET "/riesgo/ranking?granularidad=semana"; contiene '"fecha_objetivo":"2026-02-09"'; contiene '"colonia":"Colonia Prueba B"'
llamar 200 "el ranking de día sigue funcionando" GET "/riesgo/ranking?granularidad=dia"; contiene '"fecha_objetivo":"2026-02-05"'
if sql "INSERT INTO version_modelo (nombre_algoritmo, version, version_dataset, variables_usadas, hiperparametros, periodo_eval_inicio, periodo_eval_fin, k_evaluacion, granularidad, es_activa)
        VALUES ('BASELINE_PROMEDIO', 'dia-otra', 'h', '[]', '{}', '2026-01-01', '2026-01-31', 20, 'DIA', true)" >/dev/null; then
  echo "FALLA dos versiones activas del mismo horizonte"; fallos=$((fallos + 1)); else echo "ok    la base rechaza dos versiones activas del mismo horizonte"; fi

echo "== Si solo hay un modelo activo (semana sí, día no)"
sql "UPDATE version_modelo SET es_activa = false WHERE version = 'dia-prueba'" >/dev/null
llamar 200 "/modelos/activo trae el modelo que hay" GET /modelos/activo; contiene '"granularidad":"semana"'; no_contiene '"granularidad":"dia"'
llamar 404 "ranking sin granularidad (dia) y sin modelo de día" GET "/riesgo/ranking"; contiene "dia"
llamar 404 "mapa del día sin modelo de día" GET "/riesgo/mapa?granularidad=dia"
llamar 200 "ranking de la semana sí responde" GET "/riesgo/ranking?granularidad=semana"; contiene '"granularidad":"semana"'
sql "UPDATE version_modelo SET es_activa = false" >/dev/null
llamar 404 "sin ningún modelo activo, /modelos/activo" GET /modelos/activo; contiene "No hay un modelo activo"

corrida() { sql "SELECT id_corrida FROM corrida_pipeline WHERE parametros->>'etiqueta' = '$1'"; }
activas_ahora() { sql "SELECT string_agg(version, ',' ORDER BY version) FROM version_modelo WHERE es_activa"; }
esperar_activas() {  # esperar_activas DESCRIPCION VERSIONES
  local ahora; ahora=$(activas_ahora)
  if [ "$ahora" = "$2" ]; then echo "ok      $1: activas $2"; else echo "FALLA   $1: activas '$ahora', esperado '$2'"; fallos=$((fallos + 1)); fi
}

echo "== SC-008 L7: gobierno de activar (solo ADMIN_DATOS, con motivo y bitácora)"
C1=$(corrida C1_DIA); C2=$(corrida C2_SEMANA); C3=$(corrida C3_AMBOS); C4=$(corrida C4_FALTA); C5=$(corrida C5_SIN_PRUEBA); C6=$(corrida C6_PANEL)
C7=$(corrida C7_ERROR); C8=$(corrida C8_HUECO); C9=$(corrida C9_TRASLAPE); C10=$(corrida C10_DIA_2); C11=$(corrida C11_VACIA)
TOKEN_ADMIN=$(token_de admin@ejemplo.mx); TOKEN_MANDO=$(token_de mando@ejemplo.mx)
MOTIVO='"motivo":"Nuevo entrenamiento aprobado por el comité"'
echo "-- 401 sin sesión"
TOKEN=""
llamar 401 "GET /modelos sin token" GET /modelos
llamar 401 "POST /modelos/activar sin token" POST /modelos/activar "{\"id_corrida\":$C1,$MOTIVO}"
llamar 401 "GET /modelos/activaciones sin token" GET /modelos/activaciones
echo "-- 403 por rol"
TOKEN=$TOKEN_MANDO
llamar 403 "MANDO: GET /modelos" GET /modelos
llamar 403 "MANDO: POST /modelos/activar" POST /modelos/activar "{\"id_corrida\":$C1,$MOTIVO}"
llamar 403 "MANDO: GET /modelos/activaciones" GET /modelos/activaciones
TOKEN=$TOKEN_ANALISTA
llamar 200 "ANALISTA: GET /modelos" GET /modelos; contiene '"id_corrida"'; contiene 'dia-prueba'; contiene '"metricas_prueba"'; no_contiene hiperparametros; no_contiene variables_usadas
llamar 403 "ANALISTA: POST /modelos/activar" POST /modelos/activar "{\"id_corrida\":$C1,$MOTIVO}"
llamar 403 "ANALISTA: GET /modelos/activaciones" GET /modelos/activaciones
esperar_activas "el rechazo no activó nada" ""
TOKEN=$TOKEN_ADMIN
echo "-- validaciones (ADMIN_DATOS): no cambian nada"
llamar 422 "motivo corto" POST /modelos/activar "{\"id_corrida\":$C1,\"motivo\":\"corto\"}"
llamar 422 "sin motivo" POST /modelos/activar "{\"id_corrida\":$C1}"
llamar 422 "campo extra" POST /modelos/activar "{\"id_corrida\":$C1,$MOTIVO,\"es_activa\":true}"
llamar 404 "corrida inexistente" POST /modelos/activar "{\"id_corrida\":999999,$MOTIVO}"
llamar 404 "una corrida que no es de predecir" POST /modelos/activar "{\"id_corrida\":$C6,$MOTIVO}"
llamar 404 "una corrida con error" POST /modelos/activar "{\"id_corrida\":$C7,$MOTIVO}"
llamar 409 "falta una versión del juego" POST /modelos/activar "{\"id_corrida\":$C4,$MOTIVO}"; contiene "999999"
llamar 409 "una versión sin prueba medida" POST /modelos/activar "{\"id_corrida\":$C5,$MOTIVO}"; contiene "prueba"
llamar 409 "grupos con hueco (1 y 3 a 5)" POST /modelos/activar "{\"id_corrida\":$C8,$MOTIVO}"; contiene "hueco"
llamar 409 "grupos que se traslapan (1 y 1 a 3)" POST /modelos/activar "{\"id_corrida\":$C9,$MOTIVO}"; contiene "traslapan"
llamar 409 "juego sin versiones" POST /modelos/activar "{\"id_corrida\":$C11,$MOTIVO}"
esperar_activas "ninguna validación activó nada" ""
llamar 200 "sin activaciones todavía" GET /modelos/activaciones; contiene '"activaciones":[]'
echo "-- activar de verdad"
llamar 200 "ADMIN_DATOS activa el juego de día" POST /modelos/activar "{\"id_corrida\":$C1,$MOTIVO}"; contiene dia-prueba; contiene '"activo":true'
esperar_activas "juego C1" "dia-prueba"
llamar 200 "/modelos/activo ya trae el modelo de día" GET /modelos/activo; contiene '"version":"dia-prueba"'
llamar 200 "GET /modelos marca la corrida activa" GET /modelos; contiene '"activo":true'
[ "$(sql "SELECT count(*) FROM activacion_modelo WHERE id_corrida = $C1 AND length(motivo) >= 10 AND id_usuario = (SELECT id_usuario FROM usuario WHERE correo = 'admin@ejemplo.mx')")" = 1 ] \
  && echo "ok      activacion_modelo guarda quién y por qué" || { echo "FALLA   activacion_modelo no guardó la activación"; fallos=$((fallos + 1)); }
[ "$(sql "SELECT count(*) FROM bitacora_auditoria WHERE accion = 'ACTIVAR_MODELO' AND codigo_respuesta = 200")" = 1 ] \
  && echo "ok      la bitácora de auditoría anotó ACTIVAR_MODELO" || { echo "FALLA   falta ACTIVAR_MODELO en la bitácora"; fallos=$((fallos + 1)); }
llamar 409 "activar otra vez el mismo juego" POST /modelos/activar "{\"id_corrida\":$C1,$MOTIVO}"; contiene "ya es el modelo activo"
llamar 200 "activar el juego de día y semana" POST /modelos/activar "{\"id_corrida\":$C3,$MOTIVO}"
esperar_activas "juego C3" "dia-prueba,semana-prueba"
llamar 409 "el juego de semana ya está activo" POST /modelos/activar "{\"id_corrida\":$C2,$MOTIVO}"
llamar 200 "otro juego de día reemplaza al anterior y deja la semana" POST /modelos/activar "{\"id_corrida\":$C10,$MOTIVO}"
esperar_activas "juego C10" "dia-prueba-2,semana-prueba"
[ "$(sql "SELECT versiones_previas::text FROM activacion_modelo WHERE id_corrida = $C10")" != "" ] && echo "ok      se guardaron las versiones previas" || { echo "FALLA   sin versiones previas"; fallos=$((fallos + 1)); }
llamar 200 "volver al juego de día anterior" POST /modelos/activar "{\"id_corrida\":$C1,$MOTIVO}"
esperar_activas "vuelta a C1" "dia-prueba,semana-prueba"
llamar 200 "GET /modelos/activaciones lista las activaciones, la más reciente primero" GET /modelos/activaciones; veces '"id_activacion"' 4; contiene admin@ejemplo.mx
[ "$(sql "SELECT count(*) FROM bitacora_auditoria WHERE accion = 'ACTIVAR_MODELO'")" = 4 ] && echo "ok      4 activaciones en la bitácora" || { echo "FALLA   bitácora de activaciones"; fallos=$((fallos + 1)); }
sql "UPDATE version_modelo SET es_activa = false" >/dev/null
TOKEN=$TOKEN_ANALISTA

echo "== SC-008 L8: pasos (horizonte) en el riesgo y modelos activos por grupo"
C12=$(corrida C12_GRUPOS)
TOKEN=$TOKEN_ADMIN
llamar 200 "activar el juego de día con dos grupos contiguos (paso 1 y pasos 2 a 7)" POST /modelos/activar "{\"id_corrida\":$C12,$MOTIVO}"; contiene dia-g27; contiene dia-prueba
esperar_activas "juego C12" "dia-g27,dia-prueba"
TOKEN=$TOKEN_ANALISTA
llamar 200 "/modelos/activo trae un modelo por grupo" GET /modelos/activo; veces '"granularidad":"dia"' 2; contiene '"pasos_desde":1'; contiene '"pasos_hasta":1'; contiene '"pasos_desde":2'; contiene '"pasos_hasta":7'
llamar 200 "ranking sin pasos: el paso 1 de siempre" GET "/riesgo/ranking?granularidad=dia"; contiene '"pasos":1'; contiene '"fecha_objetivo":"2026-02-05"'; veces '"id_colonia"' 6
llamar 200 "ranking del paso 2" GET "/riesgo/ranking?granularidad=dia&pasos=2"; contiene '"pasos":2'; contiene '"fecha_objetivo":"2026-02-07"'; contiene '"colonia":"Colonia Prueba A"'; contiene '"total":5'; contiene '"score_riesgo":95'
llamar 200 "ranking del paso 3" GET "/riesgo/ranking?granularidad=dia&pasos=3"; contiene '"fecha_objetivo":"2026-02-08"'
llamar 200 "ranking del paso 2 con su fecha" GET "/riesgo/ranking?granularidad=dia&pasos=2&fecha_objetivo=2026-02-07"; contiene '"pasos":2'
llamar 404 "la fecha del paso 3 no es del paso 2" GET "/riesgo/ranking?granularidad=dia&pasos=2&fecha_objetivo=2026-02-08"; contiene "2026-02-07"
llamar 404 "paso dentro del grupo activo pero sin predicciones" GET "/riesgo/ranking?granularidad=dia&pasos=5"; contiene "5 paso"
llamar 404 "paso que ningún modelo activo cubre" GET "/riesgo/ranking?granularidad=dia&pasos=8"; contiene "8 paso"
llamar 422 "pasos = 0" GET "/riesgo/ranking?granularidad=dia&pasos=0"
llamar 422 "pasos de día más allá de 70" GET "/riesgo/ranking?granularidad=dia&pasos=71"
llamar 422 "pasos de semana más allá de 10" GET "/riesgo/ranking?granularidad=semana&pasos=11"; contiene "10"
llamar 422 "pasos no numérico" GET "/riesgo/ranking?granularidad=dia&pasos=dos"
llamar 200 "mapa del paso 2" GET "/riesgo/mapa?granularidad=dia&pasos=2"; contiene '"pasos":2'; veces '"id_colonia"' 5
llamar 200 "mapa sin pasos" GET "/riesgo/mapa?granularidad=dia"; contiene '"pasos":1'
llamar 200 "colonia A en el paso 2" GET "/riesgo/colonias/$A?granularidad=dia&pasos=2"; contiene '"pasos":2'; contiene '"score_riesgo":95'; contiene '"cambio_indice":null'
llamar 200 "colonia A sin pasos: sube como siempre" GET "/riesgo/colonias/$A?granularidad=dia"; contiene '"pasos":1'; contiene '"cambio_indice":10'
llamar 404 "colonia sin predicción en ese paso (F)" GET "/riesgo/colonias/$(sql "SELECT id_colonia FROM colonia WHERE nombre_oficial = 'Colonia Prueba F'")?granularidad=dia&pasos=2"
if sql "INSERT INTO prediccion_riesgo (id_version_modelo, id_colonia, fecha_objetivo, horizonte, pasos, score_riesgo, nivel_prioridad, posicion_ranking, en_top_k)
        SELECT id_version_modelo, $A, '2026-02-07', 'DIA', 2, 1, 'BAJO', 1, false FROM version_modelo WHERE version = 'dia-g27'" >/dev/null; then
  echo "FALLA la base aceptó una predicción repetida del mismo paso"; fallos=$((fallos + 1)); else echo "ok    la base rechaza una predicción repetida del mismo paso"; fi
if sql "INSERT INTO prediccion_riesgo (id_version_modelo, id_colonia, fecha_objetivo, horizonte, pasos, score_riesgo, nivel_prioridad, posicion_ranking, en_top_k)
        SELECT id_version_modelo, $A, '2026-02-07', 'DIA', 0, 1, 'BAJO', 1, false FROM version_modelo WHERE version = 'dia-g27'" >/dev/null; then
  echo "FALLA pasos = 0"; fallos=$((fallos + 1)); else echo "ok    la base rechaza pasos = 0"; fi
no_contiene_hiperparametros() { llamar 200 "/modelos/activo sin hiperparámetros" GET /modelos/activo; no_contiene hiperparametros; no_contiene variables_usadas; }
no_contiene_hiperparametros
sql "UPDATE version_modelo SET es_activa = false" >/dev/null
llamar 404 "sin modelos activos, el ranking del paso 2" GET "/riesgo/ranking?granularidad=dia&pasos=2"

echo "== SC-008 L1: importación de CSV con hash por archivo"
D=$(mktemp -d)
CAB="fecha_hecho,tipo_robo,colonia,forma_accion"
printf '%s\n' "$CAB,calle" \
  "2026-02-10,CASA_HABITACION,Colonia Prueba A,SIN_VIOLENCIA,Calle Secreta 123" \
  "2026-02-10,negocio,colonia prueba b,con violencia,Calle Oculta 9" \
  "2026-02-11,TRANSEUNTE,Colonia Prueba C,CON_VIOLENCIA,Av. Privada 5" \
  "2026-02-12,VEHICULO,Colonia Prueba D,SIN_VIOLENCIA,Otra Calle 1" > "$D/valido.csv"
printf '\xef\xbb\xbf%s\r\n%s\r\n' "$CAB" "2026-02-13,DIVERSOS,Colonia Prueba E,SIN_VIOLENCIA" > "$D/bom_crlf.csv"
printf '%s\n' "$CAB" \
  "2026-02-14,CASA_HABITACION,Colonia Prueba A,SIN_VIOLENCIA" \
  "2099-01-01,CASA_HABITACION,Colonia Prueba A,SIN_VIOLENCIA" \
  "2026-02-14,ROBO_INVENTADO,Colonia Prueba A,SIN_VIOLENCIA" \
  "2026-02-14,CASA_HABITACION,Colonia Que No Existe,SIN_VIOLENCIA" \
  "2026-02-14,CASA_HABITACION,Colonia Prueba A,A_MEDIAS" \
  "14/02/2026,CASA_HABITACION,Colonia Prueba A,SIN_VIOLENCIA" \
  "2026-02-14,CASA_HABITACION" \
  "2026-02-15,AUTOPARTES,Colonia Prueba B,SIN_VIOLENCIA" > "$D/mezcla.csv"
printf '%s\n' "$CAB" "2099-01-01,CASA_HABITACION,Colonia Prueba A,SIN_VIOLENCIA" "2026-02-14,XX,Colonia Prueba A,SIN_VIOLENCIA" > "$D/todo_malo.csv"
printf '%s\n' "fecha_hecho,tipo_robo,colonia" "2026-02-10,CASA_HABITACION,Colonia Prueba A" > "$D/falta_columna.csv"
printf '%s\n' "$CAB" > "$D/solo_encabezado.csv"
python3 -c "print('$CAB'); [print('2026-02-10,CASA_HABITACION,Colonia Prueba A,SIN_VIOLENCIA') for _ in range(30000)]" > "$D/grande.csv"
lotes() { sql "SELECT count(*) FROM lote_carga WHERE tipo_carga = 'CSV'"; }
robos_csv() { sql "SELECT count(*) FROM robo_reportado WHERE origen = 'CSV'"; }
TOKEN=""
subir 401 "sin sesión" "$D/valido.csv"
llamar 401 "GET /lotes sin sesión" GET /lotes
TOKEN=$TOKEN_MANDO
subir 403 "MANDO no importa" "$D/valido.csv"
llamar 403 "MANDO no ve los lotes" GET /lotes
TOKEN=$TOKEN_ANALISTA
[ "$(lotes)" = 0 ] && echo "ok      sin lotes CSV al empezar" || { echo "FALLA   ya había lotes CSV"; fallos=$((fallos + 1)); }
echo "-- rechazos del archivo completo: no crean lote ni registros"
subir 415 "Content-Type distinto de text/csv" "$D/valido.csv" application/json
subir 413 "archivo de más de 1 MB" "$D/grande.csv"; contiene "1 MB"
subir 422 "falta una columna" "$D/falta_columna.csv"; contiene forma_accion
subir 422 "solo encabezado" "$D/solo_encabezado.csv"; contiene "filas de datos"
subir 422 "ninguna fila válida" "$D/todo_malo.csv"; contiene "fila 1"
subir 422 "ninguna fila válida, otra vez: el hash no se quemó" "$D/todo_malo.csv"
[ "$(lotes)" = 0 ] && [ "$(robos_csv)" = 0 ] && echo "ok      nada se guardó" || { echo "FALLA   los rechazos guardaron algo"; fallos=$((fallos + 1)); }
echo "-- importar"
subir 201 "archivo válido (4 filas, con columna calle)" "$D/valido.csv" text/csv "/accidentes/importar-csv?nombre_archivo=valido.csv"
contiene '"insertadas":4'; contiene '"rechazadas":0'; contiene '"leidas":4'; contiene '"id_lote"'; contiene '"columnas_ignoradas":["calle"]'; no_contiene Secreta
subir 409 "el mismo archivo otra vez" "$D/valido.csv"; contiene "ya se importó"; contiene "lote"
subir 201 "con BOM y CRLF" "$D/bom_crlf.csv" text/csv "/accidentes/importar-csv?nombre_archivo=bom_crlf.csv"; contiene '"insertadas":1'
subir 201 "archivo con rechazos por fila" "$D/mezcla.csv" text/csv "/accidentes/importar-csv?nombre_archivo=mezcla.csv"
contiene '"insertadas":2'; contiene '"rechazadas":6'; contiene '"leidas":8'
contiene "fecha futura"; contiene "tipo de robo desconocido"; contiene "colonia no encontrada"; contiene "forma de acción"; contiene "fecha inválida"; contiene "incompleta"
contiene '"fila":2'; contiene '"fila":7'
[ "$(lotes)" = 3 ] && echo "ok      3 lotes CSV" || { echo "FALLA   lotes CSV: $(lotes)"; fallos=$((fallos + 1)); }
[ "$(robos_csv)" = 7 ] && echo "ok      7 registros con origen CSV" || { echo "FALLA   registros CSV: $(robos_csv)"; fallos=$((fallos + 1)); }
[ "$(sql "SELECT count(*) FROM robo_reportado r JOIN lote_carga l USING (id_lote) WHERE r.origen = 'CSV' AND l.tipo_carga = 'CSV' AND r.fila_origen IS NOT NULL AND r.estado_colonia = 'VALIDADA' AND NOT r.requiere_verificacion AND r.forma_accion IS NOT NULL")" = 7 ] \
  && echo "ok      cada registro con su lote, su fila de origen y su forma de acción" || { echo "FALLA   registros CSV mal formados"; fallos=$((fallos + 1)); }
[ "$(sql "SELECT registros_leidos || '/' || registros_validos || '/' || registros_excluidos FROM lote_carga WHERE nombre_archivo = 'mezcla.csv'")" = "8/2/6" ] && echo "ok      el lote anota leídas, válidas y excluidas" || { echo "FALLA   conteos del lote"; fallos=$((fallos + 1)); }
[ "$(sql "SELECT count(*) FROM historial_robo h JOIN robo_reportado r USING (id_robo) WHERE r.origen = 'CSV' AND h.accion = 'CREAR' AND h.id_usuario = (SELECT id_usuario FROM usuario WHERE correo = 'analista@ejemplo.mx')")" = 7 ] \
  && echo "ok      el historial anotó 7 altas del analista" || { echo "FALLA   historial de la importación"; fallos=$((fallos + 1)); }
[ "$(sql "SELECT count(*) FROM bitacora_auditoria WHERE accion = 'IMPORTAR_CSV' AND codigo_respuesta = 201")" = 3 ] && echo "ok      la bitácora anotó 3 importaciones" || { echo "FALLA   bitácora de importaciones"; fallos=$((fallos + 1)); }
echo "-- lo importado se ve y no trae calle"
llamar 200 "listado de origen CSV" GET "/accidentes?origen=CSV&page_size=50"; contiene '"total":7'; contiene '"origen":"CSV"'; no_contiene Secreta; no_contiene calle
llamar 200 "GET /lotes (ANALISTA)" GET /lotes; contiene valido; contiene mezcla.csv; contiene bom_crlf; contiene '"registros_validos":2'; contiene analista@ejemplo.mx; no_contiene hash
TOKEN=$TOKEN_ADMIN; llamar 200 "GET /lotes (ADMIN_DATOS)" GET /lotes; TOKEN=$TOKEN_ANALISTA
echo "-- una importación marca los modelos como desactualizados"
sql "UPDATE version_modelo SET es_activa = true WHERE version = 'dia-prueba'" >/dev/null
reiniciar_entrenamiento; llamar 200 "antes de importar" GET /modelos/activo; contiene '"datos_modificados_desde_entrenamiento":false'
printf '%s\n' "$CAB" "2026-02-20,MOTOCICLETA,Colonia Prueba A,SIN_VIOLENCIA" > "$D/nuevo.csv"
subir 201 "importar un archivo nuevo" "$D/nuevo.csv"
llamar 200 "después de importar" GET /modelos/activo; contiene '"datos_modificados_desde_entrenamiento":true'
sql "UPDATE version_modelo SET es_activa = false" >/dev/null
rm -rf "$D"

echo
[ "$fallos" = 0 ] && echo "TODO OK" || { echo "$fallos FALLAS"; exit 1; }
