#!/usr/bin/env bash
# Pruebas smoke del front (SC-009) contra web_test (:8081, perfil `test`), que sirve ./web y proxea a api_test.
# Comprueba assets locales, páginas y marcadores del HTML, y los endpoints que el front usa (riesgo/resumen, modelos).
# Requiere haber corrido antes scripts/prueba_riesgo.sh (crea la base de prueba con predicciones sintéticas) y SEED_PASSWORD.
# No toca la base real. Uso: scripts/prueba_front.sh
set -u
cd "$(dirname "$0")/.."
WEB="${1:-http://localhost:8081}"
BASE="$WEB/api/v1"
PASS="${SEED_PASSWORD:?exporta SEED_PASSWORD (la misma del seed)}"
TMP=$(mktemp)
trap 'rm -f "$TMP"' EXIT
fallos=0
TOKEN=""

ok() { echo "ok    $1"; }
falla() { echo "FALLA $1"; fallos=$((fallos + 1)); }
llamar() {  # llamar ESPERADO DESCRIPCION URL_COMPLETA
  local esperado=$1 desc=$2 url=$3
  local opts=(-s -o "$TMP" -w '%{http_code}' "$url")
  [ -n "$TOKEN" ] && opts+=(-H "Authorization: Bearer $TOKEN")
  CODIGO=$(curl "${opts[@]}")
  if [ "$CODIGO" = "$esperado" ]; then ok "$desc ($CODIGO)"; else falla "$desc: esperado $esperado, obtenido $CODIGO"; cat "$TMP"; echo; fi
}
contiene() { if grep -qF -- "$1" "$TMP"; then ok "  contiene $1"; else falla "  falta $1 en: $(head -c 300 "$TMP")"; fi; }
tipo_de() {  # tipo_de RUTA FRAGMENTO_DEL_CONTENT_TYPE
  local t; t=$(curl -sI "$WEB/$1" | tr -d '\r' | grep -i '^content-type:' | head -1)
  if echo "$t" | grep -qi "$2"; then ok "$1 sirve como $2"; else falla "$1: content-type '$t', esperado $2"; fi
}
token_de() { curl -s -X POST "$BASE/auth/login" -H 'Content-Type: application/json' -d "{\"correo\":\"$1\",\"password\":\"$PASS\"}" | grep -o '"access_token":"[^"]*"' | cut -d'"' -f4; }
sql() { docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d riesgo_robos_test -tA -v ON_ERROR_STOP=1 -c "$0"' "$1" 2>&1; }

echo "== Preparación: web_test y modelo de día activo"
docker compose --profile test up -d api_test web_test >/dev/null 2>&1
for _ in $(seq 1 60); do curl -sf "$WEB/login.html" >/dev/null && curl -sf "$WEB/api/health" >/dev/null && break; sleep 1; done  # también espera a api_test (migra al arrancar): sin esto el primer login falla en CI
[ "$(sql "SELECT count(*) FROM version_modelo WHERE version = 'dia-prueba'")" = 1 ] || { echo "FALLA: falta la base de prueba; corre antes scripts/prueba_riesgo.sh"; exit 1; }
sql "UPDATE version_modelo SET es_activa = (version = 'dia-prueba')" >/dev/null
trap 'sql "UPDATE version_modelo SET es_activa = false" >/dev/null; rm -f "$TMP"' EXIT

echo "== Páginas"
for p in login.html index.html accidentes.html; do llamar 200 "GET /$p" "$WEB/$p"; done

echo "== Assets locales: ninguna página pide recursos a un CDN"
for p in login index accidentes; do
  if grep -qE 'cdn\.tailwindcss\.com|fonts\.googleapis\.com|fonts\.gstatic\.com|unpkg\.com|cdnjs\.cloudflare\.com|cdn\.jsdelivr\.net' "web/$p.html"; then falla "$p.html todavía carga de un CDN"; else ok "$p.html sin CDN"; fi
done
for f in vendor/tailwind.js vendor/leaflet/leaflet.js vendor/leaflet/leaflet.css css/compartido.css; do llamar 200 "GET /$f" "$WEB/$f"; done
tipo_de vendor/tailwind.js javascript; tipo_de vendor/leaflet/leaflet.css text/css; tipo_de css/compartido.css text/css
for f in vendor/fonts/PlusJakartaSans.woff2 vendor/fonts/MaterialSymbolsOutlined.woff2; do llamar 200 "GET /$f" "$WEB/$f"; done
for f in vendor/fonts/MaterialSymbolsOutlined.woff2 css/compartido.css js/dashboard.js; do
  curl -sI "$WEB/$f" | tr -d '\r' | grep -qi '^cache-control: no-cache' && ok "$f se revalida siempre (sin caché vieja tras un despliegue)" || falla "$f sin Cache-Control: no-cache"
done
for f in Dockerfile nginx.conf nginx.test.conf; do llamar 404 "GET /$f no se sirve" "$WEB/$f"; done

echo "== Marcadores del HTML (botón compartido, calendario, comparación, regreso, mapa)"
grep -q 'btn-encabezado' web/index.html && grep -q 'btn-encabezado' web/accidentes.html && ok "botón compartido en index y accidentes" || falla "falta la clase btn-encabezado en index.html o accidentes.html"
grep -q 'Volver al modelo predictivo' web/accidentes.html && ok "accidentes.html: Volver al modelo predictivo" || falla "accidentes.html sin «Volver al modelo predictivo»"
grep -q 'id="calendarioPeriodo"' web/index.html && ok "index.html: calendarioPeriodo (mismo calendario en Día y Semana)" || falla "index.html sin #calendarioPeriodo"
grep -q 'id="fechaObjetivo"' web/index.html && falla "el <input type=date> del día sigue en index.html" || ok "sin <input type=date> (Día usa el calendario)"
grep -q 'panelModelos\|btnCompararModelos' web/index.html && falla "index.html aún trae la comparación de modelos" || ok "sin comparación de modelos (función retirada)"
grep -q 'id="btnVolverGeneral"' web/index.html && falla "«Volver al dashboard general» sigue en el encabezado" || ok "sin botón de volver en el encabezado"
grep -q 'id="resumenGeneral"' web/index.html && falla "la franja resumenGeneral sigue en index.html" || ok "sin franja resumenGeneral (el resumen vive en el panel derecho)"
grep -q 'id="tituloPanel"' web/index.html && grep -q 'btn-resumen-periodo' web/js/dashboard.js && ok "panel derecho: título dinámico y botón «Resumen del periodo»" || falla "falta #tituloPanel o .btn-resumen-periodo"
grep -q 'data-vista' web/index.html && falla "index.html aún oculta paneles con data-vista" || ok "tres paneles siempre visibles"
grep -q 'id="mapaLeaflet"' web/index.html && ok "index.html: mapaLeaflet" || falla "index.html sin #mapaLeaflet"
grep -q 'id="semanaObjetivo"' web/index.html && falla "el <select> de semana sigue en index.html" || ok "sin <select> de semana"
grep -q 'avisoDesactualizado' web/js/dashboard.js && falla "el párrafo ámbar de desactualizado sigue en dashboard.js" || ok "párrafo ámbar reemplazado por la insignia"
grep -q 'insigniaModelo' web/js/util.js && ok "util.js: insigniaModelo" || falla "util.js sin insigniaModelo"

echo "== Reglas del proyecto en el front (sin calle, aviso sin modelo, escape de texto de la API)"
if grep -rnE '\.calle\b|"calle"|name="calle"|id="calle"' web/*.html web/js | grep -q .; then falla "el front lee o pide el campo calle"; else ok "el front no lee ni pide el campo calle (solo avisos «sin calle»)"; fi
grep -q 'No hay un modelo activo' web/js/dashboard.js && ok "dashboard.js: aviso de que no hay modelo activo" || falla "dashboard.js sin aviso de modelo inactivo"
grep -q 'datos_modificados_desde_entrenamiento' web/js/util.js && ok "util.js: aviso de datos cambiados tras entrenar" || falla "util.js sin datos_modificados_desde_entrenamiento"
grep -qE 'function esc\(' web/js/util.js && ok "util.js: esc() para escapar texto de la API" || falla "util.js sin esc()"
for j in dashboard accidentes; do
  [ "$(grep -c 'esc(' "web/js/$j.js")" -gt 0 ] && ok "$j.js usa esc()" || falla "$j.js no usa esc()"
done

echo "== API que usa el front"
TOKEN=$(token_de mando@ejemplo.mx); [ -n "$TOKEN" ] || { echo "FALLA: no hay sesión (¿SEED_PASSWORD?)"; exit 1; }
T_MANDO=$TOKEN; T_ANALISTA=$(token_de analista@ejemplo.mx)
TOKEN=""; llamar 401 "resumen sin token" "$BASE/riesgo/resumen?granularidad=dia"
TOKEN=$T_MANDO
llamar 200 "MANDO: GET /riesgo/resumen" "$BASE/riesgo/resumen?granularidad=dia"
for c in '"modelo"' '"version"' '"fecha_objetivo"' '"total"' '"promedio"' '"por_nivel"' '"MUY_ALTO"' '"top"' '"cambio_promedio"'; do contiene "$c"; done
llamar 404 "resumen de una fecha sin predicciones" "$BASE/riesgo/resumen?granularidad=dia&fecha_objetivo=2026-03-01"
llamar 404 "resumen de la granularidad sin modelo" "$BASE/riesgo/resumen?granularidad=semana"
llamar 422 "resumen con granularidad inválida" "$BASE/riesgo/resumen?granularidad=mes"
llamar 403 "MANDO no ve la comparación de modelos" "$BASE/modelos"
TOKEN=$T_ANALISTA; llamar 200 "ANALISTA: GET /modelos" "$BASE/modelos"; contiene '"juegos"'

echo
[ "$fallos" = 0 ] && echo "TODO OK" || { echo "$fallos FALLAS"; exit 1; }
