# Pendientes, riesgos y errores

Estado al 3 de noviembre de 2026, sobre la rama `feat/sc-007-saneamiento` (desde `feat/sc-005-riesgo-real`; SC-007 resuelve R9, R10, R12–R17, R19 y la parte de seguridad de R20; evidencia en [saneamiento_evidencia.md](saneamiento_evidencia.md)) con el stack local levantado (`docker compose up`: `web`, `api`, `db`). Los comandos usan `http://localhost:8080` (nginx) y `curl`. Actualizado tras la revisión del pipeline (R15–R20) y la verificación contra el stack real.

**Autenticación en los comandos (desde el 2026-11-02):** todas las rutas, salvo `/auth/login` y `/health`, exigen token. Los comandos que llevan `-H "$AUTH"` suponen esto, con la contraseña con que se cargó el seed (`SEED_PASSWORD`; si no se definió, el valor por defecto de `api/app/seed.py`):

```bash
TOKEN=$(curl -s -X POST localhost:8080/api/v1/auth/login -H 'content-type: application/json' \
  -d "{\"correo\":\"admin@ejemplo.mx\",\"password\":\"$SEED_PASSWORD\"}" | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
AUTH="Authorization: Bearer $TOKEN"     # el token dura 30 minutos
```

**Cómo se marcó cada riesgo:** *Verificado* = se reprodujo en esta sesión. *Razonado* = sale de leer el código o la configuración y no se pudo reproducir hoy; se dice por qué.

Contenido: [1. Riesgos](#1-riesgos-detectados) · [2. Errores](#2-errores-que-nos-salieron) · [3. Pendientes](#3-pendientes) · [4. Limpieza de datos de prueba](#4-limpieza-de-datos-de-prueba)

---

## 1. Riesgos detectados

| ID | Riesgo | Severidad | Estado de la evidencia |
|---|---|---|---|
| R1 | ~~Sin autenticación ni roles~~ | ~~Alta~~ | **Resuelto el 2026-11-02** |
| R2 | ~~El ranking simulado no refleja los datos~~ | ~~Alta~~ | **Resuelto el 2026-11-03** (SC-005) |
| R3 | ~~Faltan pruebas automatizadas de la API y del front~~ | ~~Media~~ | **Resuelto el 2026-11-03** (SC-010: `pytest` de la API, humo del front y CI) |
| R4 | ~~Documentación del proyecto desactualizada~~ | ~~Media~~ | **Resuelto el 2026-11-03** (SC-010 L4: reporte de estado, `.drawio`, CLAUDE.md, README) |
| R5 | ~~`v_ranking_activo` no existe en la BD~~ | ~~Media~~ | **Resuelto el 2026-11-03** (migración `0006`) |
| R6 | ~~Caché del navegador sirve JS viejo~~ | ~~Media~~ | **Resuelto el 2026-11-02** (`Cache-Control: no-cache`) |
| R7 | ~~El front depende de CDN externos~~ | ~~Media~~ | **Resuelto el 2026-11-03** (SC-009: `web/vendor/`; quedan las teselas de OSM) |
| R8 | Calidad del catálogo de colonias | Media | Verificado |
| R9 | ~~Recrear `web` deja la API caída unos segundos~~ | ~~Media~~ | **Resuelto el 2026-11-03** (SC-007) |
| R10 | ~~Validación de «fecha futura» con zona horaria distinta~~ | ~~Baja~~ | **Resuelto el 2026-11-03** (SC-007) |
| R11 | Timeout de 15 s del front | Baja | Medido |
| R12 | ~~Sin límite de intentos de inicio de sesión~~ | ~~Media~~ | **Resuelto el 2026-11-03** (SC-007) |
| R13 | ~~Los usuarios del seed usan una contraseña por defecto~~ | ~~Media~~ | **Resuelto el 2026-11-03** (SC-007); rotar las contraseñas de bases ya sembradas |
| R14 | Token en `sessionStorage` (la revocación al cerrar sesión se resolvió el 2026-11-03) | Baja | Parcial: queda el token en `sessionStorage`; la cookie `HttpOnly` con CSRF es un límite documentado |
| R15 | ~~Pruebas del pipeline contra la BD real: 3 fallan~~ | ~~Media~~ | **Resuelto el 2026-11-03** (SC-007) |
| R16 | ~~El hash del dataset no coincide entre módulos~~ | ~~Media~~ | **Resuelto el 2026-11-03** (SC-007) |
| R17 | ~~La prueba (2026) se mide una vez por versión, no globalmente~~ | ~~Media~~ | **Resuelto el 2026-11-03** (SC-007) |
| R18 | El universo de colonias usa todo el historial, incluida la prueba | Baja | Corregido en el SC-008 (L2, D24); falta la verificación contra el stack real con datos de septiembre |
| R19 | ~~Semilla y hash no quedan en todos los resultados del pipeline~~ | ~~Baja~~ | **Resuelto el 2026-11-03** (SC-007) |
| R20 | Menores del pipeline (SQL con f-string y permisos resueltos el 2026-11-03; quedan el texto fijo del reporte, el F1 optimista, el frame de `evaluar` y la validación de `config`) | Baja | Parcial |

### R1. Sin autenticación ni roles (Alta) — RESUELTO el 2026-11-02

> **Resuelto el 2026-11-02.** Inicio de sesión con JWT (PyJWT, HS256, 30 min) y permisos por rol según la matriz de A5; los `TODO(JWT)` ya no existen.
>
> - **API:** `POST /v1/auth/login` y `GET /v1/auth/me`. Todas las rutas exigen token (401 sin sesión, token inválido, vencido o usuario inactivo); 403 si el rol no alcanza. `incluir_eliminados` y `solo_eliminados` solo `ADMIN_DATOS`; crear y modificar `ANALISTA` y `ADMIN_DATOS`; historial `ANALISTA` y `ADMIN_DATOS`; eliminar, restaurar y escrituras de colonias solo `ADMIN_DATOS`. El rol sale de la BD, no del token. `historial_robo` ahora guarda al usuario que actuó (antes siempre el admin).
> - **Front:** `login.html`, sesión en `sessionStorage`, 401 lleva al login, y los botones se ocultan según el rol (la API sigue validando).
> - **Clave de firma:** `JWT_SECRET` (mínimo 32 caracteres) es obligatoria en `.env`; sin ella la API no arranca.
> - **Prueba de regresión:** [scripts/prueba_api.sh](../scripts/prueba_api.sh), sección «Autenticación», caso **«R1: GET accidentes?solo_eliminados sin token»** (esperado 401; antes de la corrección respondía 200). Cubre además 401 sin token en todas las rutas protegidas (18 casos), token mal formado, **vencido** y **firmado con otra clave**, y 403/200 por rol para MANDO, ANALISTA y ADMIN_DATOS.
> - **Resultado:** `scripts/prueba_api.sh` pasa completo, 134 comprobaciones sin fallas (75 existentes antes del cambio + 59 de autenticación y roles). Verificado también en el navegador con los tres roles, `Cerrar sesión` y token inválido (vuelve al login).
> - **Lo que queda abierto** por este cambio: R12, R13 y R14.

*Descripción original del riesgo:* cualquier cliente podía listar eliminados, crear, modificar, eliminar y restaurar. Todo el historial se atribuye al administrador del seed. Los `TODO(JWT)` están en [deps.py](../api/app/deps.py) (`usuario_actual`) y en [accidentes.py](../api/app/routers/accidentes.py) (`incluir_eliminados`, eliminar y restaurar). El plan restringe eso a `ADMIN_DATOS`.

**Cómo se reprodujo (antes de la corrección)**

```bash
curl -s -o /dev/null -w "%{http_code}\n" "localhost:8080/api/v1/accidentes?solo_eliminados=true"   # entonces 200 sin token; hoy 401
```

Antes, el historial de cualquier registro en `accidentes.html` mostraba todas las acciones como «Usuario #3». Hoy muestra a quien actuó (p. ej. «Usuario #2» para el analista).

### R2. El ranking simulado no refleja los datos (Alta) — RESUELTO el 2026-11-03

> **Resuelto el 2026-11-03 (SC-005).** `/predicciones` y `/modelo/estado` se eliminaron; el dashboard lee `/riesgo/*` del modelo activo. Lo que sigue es el diagnóstico original.

`/predicciones` devuelve un ranking fijo de 8 colonias (simulado). No se calcula con los 56 mil registros: Centro Histórico es el #1 y no tiene ningún accidente. Además, la «semana actual» siempre muestra «0 reportados» porque los datos de la Fiscalía terminan el 2026-08-31. El banner «Datos de riesgo simulados» lo declara, pero alguien puede leer el orden como real.

**Cómo reproducirlo**

```bash
for i in 1 2 3 7 8; do curl -s -H "$AUTH" "localhost:8080/api/v1/accidentes?page_size=1&id_colonia=$i" | python3 -c "import sys,json;print($i, json.load(sys.stdin)['total'])"; done
# 1 → 0, 2 → 188, 3 → 162, 7 → 0, 8 → 0   (ranking: #1 Centro Histórico, #7 Campestre, #8 Jardines de Jerez)
curl -s -H "$AUTH" "localhost:8080/api/v1/accidentes?page_size=1&origen=FISCALIA" | python3 -c "import sys,json;print(json.load(sys.stdin)['items'][0]['fecha_hecho'])"   # 2026-08-31
```

En `index.html`, seleccionar San Miguel: «0 reportados · 27 oct 2026 al 2 nov 2026».

### R3. Faltan pruebas automatizadas de la API y del front (Media)

> **Actualizado el 2026-11-02.** El pipeline ya tiene 187 pruebas en `pipeline/tests/` (`pytest`; ver R15). Lo que sigue pendiente es la API y el front.

La API solo tiene [scripts/prueba_api.sh](../scripts/prueba_api.sh) y [scripts/prueba_riesgo.sh](../scripts/prueba_riesgo.sh) (scripts de `curl`, no `pytest`); el front se verificó a mano (ver [pruebas.md](pruebas.md) y [pruebasPredictivo.md](pruebasPredictivo.md)). Un cambio en el front o en las reglas de negocio de la API puede romperse sin que nada lo avise.

**Cómo reproducirlo:** `find api web -name "test_*.py"` no devuelve nada.

### R4. Documentación del proyecto desactualizada (Media)

[CLAUDE.md](../CLAUDE.md) decía que no existían `docker-compose.yml` ni `api/` y que «no hay backend, ETL ni modelo implementados», cuando ya había backend, ETL y front conectado. **Corregido** (estructura, comandos, estado del repo y discrepancias actualizados). Sigue pendiente: `Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md` referencia un `.drawio` que no está en el repo, y `docs/ReporteEstadoProyecto.md` es anterior a la API y al front actuales.

**Cómo se reprodujo:** `grep -n "Aún no existen\|Todavía no hay backend" CLAUDE.md` (hoy sin resultados).

### R5. `v_ranking_activo` no existe en la BD (Media) — RESUELTO el 2026-11-03

> **Resuelto el 2026-11-03.** La migración `0006` crea la vista. Lo que sigue es el diagnóstico original.

CLAUDE.md dice que el dashboard lee `v_ranking_activo`, pero solo existe `v_accidentes_activos`. Hoy no importa porque el riesgo es simulado; sí importará cuando exista el modelo real.

**Cómo reproducirlo**

```bash
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "select viewname from pg_views where schemaname='"'"'public'"'"'"'
# v_accidentes_activos   (no aparece v_ranking_activo)
grep -rn "v_ranking_activo" api/alembic   # sin resultados
```

### R6. El navegador conserva JS viejo tras un despliegue (Media) — RESUELTO el 2026-11-02

> **Resuelto el 2026-11-02.** [web/nginx.conf](../web/nginx.conf) envía `Cache-Control: no-cache` (con `ETag`) en `index.html`, `accidentes.html`, `login.html` y `js/*.js`; el navegador revalida y recibe `304` si no cambió (hallazgo H1 de [pruebasPredictivo.md](pruebasPredictivo.md)). Lo que sigue es el diagnóstico original.

Antes, `nginx` enviaba `ETag` y `Last-Modified` pero no `Cache-Control`, así que el navegador puede reutilizar un `api.js` o `accidentes.js` anterior. En la sesión una pestaña siguió con el `api.js` viejo después de reconstruir `web` y el cambio solo se vio al recargar.

**Cómo reproducirlo**

```bash
curl -sI localhost:8080/js/api.js | grep -i "cache-control\|etag\|last-modified"   # ETag y Last-Modified, sin Cache-Control
```

Con `accidentes.html` abierto, ejecutar `docker compose up -d --build web` tras cambiar `web/js/api.js`, y consultar `api.toString()` en la consola sin recargar: sigue siendo la versión vieja.

**Mitigación aplicada:** `Cache-Control: no-cache` para `*.js` y `*.html` en `nginx.conf`.

### R7. El front depende de CDN externos (Media)

`index.html` y `accidentes.html` cargan Tailwind (`cdn.tailwindcss.com`, que advierte en consola que no es para producción) y Google Fonts. Sin internet las páginas pierden estilos y tipografía, y `docker compose up` por sí solo no basta.

**Cómo reproducirlo:** abrir la consola en `localhost:8080`: «cdn.tailwindcss.com should not be used in production». `grep -c "cdn.tailwindcss.com\|fonts.googleapis" web/index.html web/accidentes.html` → 3 en cada una.

### R8. Calidad del catálogo de colonias (Media)

Hay 1085 colonias (1082 activas) con nombres que parecen errores o no son colonias, y posibles duplicados:

| id | Nombre | Observación |
|---|---|---|
| 401 | Hroes Len | «Héroes de León» truncado |
| 272 | Distrito LEON MX | Parece un lugar comercial, no una colonia |
| 165 | Caja Popular Coecillo | Parece un negocio |
| 759 | Planta De Pemex | Instalación, no colonia |
| 1104 | Villas Del Jazmn | «Jazmín» sin la «í» |
| 101 / 105 | Arboleda / Arboledas De Los Castillos | Posible duplicado |

También quedó sin explicar por qué la primera pasada mostraba 1067 colonias y la última 1082 (el catálogo cambió entre ejecuciones; no se sabe qué lo modificó).

**Cómo reproducirlo**

```bash
curl -s -H "$AUTH" "localhost:8080/api/v1/colonias/401"
curl -s -H "$AUTH" "localhost:8080/api/v1/colonias?activa=true&page_size=1" | python3 -c "import sys,json;print(json.load(sys.stdin)['total'])"   # 1082 hoy
```

### R9. Recrear `web` deja la API caída unos segundos (Media)

> **Resuelto el 2026-11-03 (SC-007). Causa confirmada: `up -d --build web` también reconstruye `api` y Compose 5 la recrea aunque nada cambie. Se usa `up -d --build --no-deps web`; `api` tiene `healthcheck` y `web` espera a que esté sana. Prueba: `scripts/prueba_arranque.sh`.**

Al ejecutar `docker compose up -d --build web`, `compose` mostró también `api` recién iniciada («Up 9 seconds»). Durante el arranque (aplica `alembic upgrade head` antes de servir) la primera carga da error. No se confirmó la causa exacta en `docker-compose.yml`.

**Cómo reproducirlo**

```bash
docker compose up -d --build web && curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/api/health
# 502 hasta que la api responde /health (3–10 s); en el navegador aparece «Error del servidor» con «Reintentar»
```

### R10. Validación de «fecha futura» con zona horaria distinta (Baja)

> **Resuelto el 2026-11-03 (SC-007). «Fecha futura» se compara con la fecha de México (UTC-6 fijo, sin horario de verano desde 2022). Prueba con reloj fijo a las 20:00 locales: `docker compose exec api python -m unittest app.tests.test_fecha`.**

El front limita la fecha a «hoy» según la hora del navegador. La API usa `date.today()` ([schemas.py:93](../api/app/schemas.py)) y el contenedor corre en UTC (verificado: `date` dentro de `api` da UTC). En México (UTC-6), entre las 18:00 y las 23:59 el día UTC ya es el siguiente, así que la API aceptaría directamente una fecha que para el usuario es «mañana». La UI no deja crearla, pero un cliente directo sí.

**No reproducible hoy** (eran las 15:14 hora local al verificar). Para reproducirlo después de las 18:00 hora local:

```bash
curl -s -X POST localhost:8080/api/v1/accidentes -H "$AUTH" -H 'content-type: application/json' \
  -d "{\"fecha_hecho\":\"$(date -v+1d +%F)\",\"id_tipo_robo\":3,\"id_colonia\":1128,\"forma_accion\":\"SIN_VIOLENCIA\"}"
# esperado por regla de negocio: 422; con el desfase puede devolver 201 (crea un registro de prueba)
```

### R11. Timeout de 15 s del front (Baja)

`api.js` corta las peticiones a los 15 s. Hoy es holgado (medido en la API local: colonias 12 ms, accidentes 100 filas 39 ms, con eliminados 115 ms, predicciones 8 ms). Puede quedar corto con más volumen o una BD más lenta; en ese caso el usuario vería «El servidor tardó demasiado en responder» aunque el dato exista.

**Cómo medirlo:** `curl -s -o /dev/null -w "%{time_total}s\n" -H "Authorization: Bearer $TOKEN" "localhost:8080/api/v1/accidentes?incluir_eliminados=true&page_size=100"` (el token sale de `POST /api/v1/auth/login`; con rol `ADMIN_DATOS`).

### R12. Sin límite de intentos de inicio de sesión (Media) — nuevo, 2026-11-02

> **Resuelto el 2026-11-03 (SC-007). 5 fallos por minuto por IP o por usuario dan 429 (`Demasiados intentos…`); cada intento queda en `bitacora_auditoria`. Límite: la IP viene de `X-Real-IP` y `:8000` está publicado. Prueba: sección «R12» de `scripts/prueba_api.sh`.**

A5 pide 5 intentos por minuto por IP en `/auth/login` (429). No está implementado: se pueden probar contraseñas sin freno.

**Cómo reproducirlo**

```bash
for i in $(seq 1 12); do curl -s -o /dev/null -w "%{http_code} " -X POST localhost:8080/api/v1/auth/login -H 'content-type: application/json' -d '{"correo":"admin@ejemplo.mx","password":"incorrecta"}'; done
# 401 401 401 401 401 401 401 401 401 401 401 401   (esperado por A5: 429 desde el sexto)
```

**Mitigación pendiente:** límite por IP y por correo (en nginx con `limit_req`, o en la API); registrar los fallos en `bitacora_auditoria`.

### R13. Los usuarios del seed usan una contraseña por defecto (Media) — nuevo, 2026-11-02

> **Resuelto el 2026-11-03 (SC-007). El seed ya no corre sin `SEED_PASSWORD` (mínimo 8 caracteres, distinta de «dev-cambiar») y existe `POST /auth/cambiar-password`. Las bases ya sembradas conservan su hash: rotar con ese endpoint.**

`python -m app.seed` crea `mando@`, `analista@` y `admin@ejemplo.mx` con la contraseña `SEED_PASSWORD`, que si no se define vale un valor por defecto escrito en [seed.py](../api/app/seed.py). Con autenticación real, quien conozca ese valor entra como administrador de datos.

**Cómo reproducirlo:** iniciar sesión con `admin@ejemplo.mx` y el valor por defecto de `SEED_PASSWORD` (línea 18 de `api/app/seed.py`); `scripts/prueba_api.sh` lo hace en su primer bloque.

**Mitigación pendiente:** definir `SEED_PASSWORD` distinta en cualquier entorno que no sea la máquina local, o no cargar los usuarios de ejemplo; flujo para cambiar contraseña.

### R14. Token en `sessionStorage` y sin revocación (Baja) — nuevo, 2026-11-02

> **Parcial, 2026-11-03 (SC-007). `POST /auth/logout` y el cambio de contraseña revocan los tokens emitidos antes (sin tabla nueva: se apoya en `bitacora_auditoria`) y `auth.js` lo llama al cerrar sesión. Sigue abierto: el token vive en `sessionStorage`; la cookie `HttpOnly` con CSRF queda fuera y es un límite documentado.**

El token vive en `sessionStorage` (se pierde al cerrar la pestaña, pero lo puede leer cualquier script de la página) y «Cerrar sesión» solo lo borra del navegador: el token sigue siendo válido hasta cumplir los 30 minutos. El front escapa todo texto de la API, lo que reduce el riesgo de XSS, y la API revisa en cada petición que el usuario siga activo y con su rol vigente.

**Razonado, no reproducido como ataque.** Para ver la parte de revocación: iniciar sesión, copiar `Authorization` de una petición, cerrar sesión y repetir la petición con `curl`; sigue respondiendo 200 hasta que vence.

**Mitigación pendiente:** lista de tokens revocados o cookie `HttpOnly` con CSRF si se quiere cerrar este hueco.

### R15. Pruebas del pipeline contra la BD real: 3 fallan (Media) — nuevo, 2026-11-02

> **Resuelto el 2026-11-03 (SC-007). `pytest` corre contra `riesgo_robos_test` (`TEST_DATABASE_URL`, con guarda `_test`); 212 pasadas, 0 fallas.**

La regla del pipeline dice que sus pruebas usan datos sintéticos y no la BD real. `tests/test_activar.py` y la parte de versiones de `tests/test_predecir.py` se conectan con `crear_engine()` a la base del stack (dentro de una transacción que se deshace). Las de `test_activar.py` suponen que no hay versiones activas, y desde que se activaron la 34 y la 35 fallan.

**Verificado (2026-11-02).** Cómo reproducirlo:

```bash
docker compose run --rm pipeline python -m pytest -q
# 3 failed, 184 passed: test_activar_deja_una_sola_version_activa_por_horizonte,
# test_activar_una_version_sin_granularidad_falla_y_no_cambia_nada,
# test_activar_una_version_que_no_existe_falla_y_conserva_la_activa   (assert [34, 35] == [])
```

Las pruebas no modifican la base (rollback); la base seguía con la 34 y la 35 activas después de correrlas.

**Mitigación pendiente:** correr esas pruebas contra una base de prueba (como `riesgo_robos_test`) o que lean solo las versiones que ellas crean en vez de comparar con la lista completa de activas.

### R16. El hash del dataset no coincide entre módulos (Media) — nuevo, 2026-11-02

> **Resuelto el 2026-11-03 (SC-007). `hash_panel` ignora `etiqueta` e incluye nombres de columna; `hash_algoritmo` 2 en `hiperparametros`; el hash anterior se reconoce (verificado con las versiones 34 y 35).**

`pipeline.predecir` recibe el panel ya etiquetado (`etiquetar(panel, g)` en `main`) y calcula `hash_panel` sobre él, así que su hash incluye la columna `etiqueta`. `panel`, `modelos`, `reporte`, `diagnostico` y `evaluar` hashean el panel sin etiqueta. El hash guardado en `version_modelo` no coincide con el de `reporte_modelos.md` para los mismos datos y una versión no se puede rastrear hasta su reporte. Además `hash_pandas_object` no incluye los nombres de columna.

**Razonado** (leyendo `predecir.py`, `panel.py`, `modelos.py`); no se comparó con datos reales. **Mitigación pendiente:** hashear siempre el panel sin etiqueta e incluir los nombres de columna.

### R17. La prueba (2026) se mide una vez por versión, no globalmente (Media) — nuevo, 2026-11-02

> **Resuelto el 2026-11-03 (SC-007). La prueba solo se mide para el modelo y los parámetros de `oficial_<g>.json`; la llave de reuso es la versión.**

`necesita_evaluar_prueba` mira solo (dataset, modelo, parámetros). `pipeline.predecir --modelo` y `--parametros` permiten medir cualquier otro modelo contra 2026 sin límite, y cada uno crea una versión nueva. Nada impide elegir el modelo con la prueba, que es lo que el protocolo prohíbe.

**Razonado.** **Mitigación pendiente:** una marca global por granularidad que bloquee medir otro modelo, o exigir que `--modelo` coincida con `oficial_<granularidad>.json`.

### R18. El universo de colonias usa todo el historial, incluida la prueba (Baja) — nuevo, 2026-11-02

> **Sin cambios en el SC-007: se documentó en D8 (`docs/ml/decisiones.md`) y la corrección queda para el SC-008.**

`construir_panel` toma como universo las colonias con al menos un registro en todo el periodo (D8). Una colonia cuyo primer robo ocurre en 2026 entra en la malla desde 2020 con ceros: aparece en el ranking de 2025 y mueve el índice percentil de las demás. Es una fuga leve y común a todos los modelos.

**Razonado.** **Mitigación pendiente:** fijar el universo con datos hasta el fin del entrenamiento, o documentar el efecto en D8.

### R19. Semilla y hash no quedan en todos los resultados del pipeline (Baja) — nuevo, 2026-11-02

> **Resuelto el 2026-11-03 (SC-007). Semilla en `reporte`, `evaluar` y `diagnostico`; `oficial_<g>.json` guarda hash y semilla y `predecir` se niega a usarlo con otros datos; los artefactos se nombran con hash y parámetros.**

- `reporte_baseline.md`, `pipeline.evaluar` y `pipeline.diagnostico` imprimen el hash pero no la semilla (el baseline `ALEATORIO` la usa).
- `artefactos/oficial_<g>.json` (lo que escribe `pipeline.modelos`) no guarda el hash del dataset donde se eligió: `predecir` puede usar una decisión tomada con otros datos sin avisar.
- `modelos.correr` guarda `<g>_<mejor>.joblib` sin hash y lo sobrescribe en cada corrida; `predecir` nombra el artefacto con `hash[:12]` sin los parámetros, así que dos parametrizaciones se pisan.

**Razonado.** **Mitigación pendiente:** imprimir la semilla en todos los reportes y guardar hash y semilla junto a cada artefacto.

### R20. Menores del pipeline (Baja) — nuevo, 2026-11-02

> **Parcial, 2026-11-03 (SC-007): `registrar_version` valida las llaves contra una lista fija y la migración `0007` limita a `pipeline_ml` a `UPDATE (es_activa)` en `version_modelo`. Siguen abiertos los puntos que no son de seguridad.**

- `registrar_version` arma el `INSERT` con f-string a partir de las llaves del dict `fila` (hoy literales de `ejecutar`; los valores van parametrizados). Conviene validar las llaves contra una lista fija.
- `reporte.seccion_final` escribe como constantes «2 registros de encuesta de prueba posteriores» y los días de las semanas de frontera: si los datos cambian, el reporte seguirá afirmando lo mismo.
- El F1 de validación usa el umbral elegido en la misma validación (optimista); la rejilla y la regla D21 también se deciden ahí. La prueba sí es limpia.
- `evaluar` pasa a los candidatos el frame de evaluación completo, con `robos` y `etiqueta`; hoy ninguno los lee, pero nada lo impide.
- `config.py` no valida que entrenamiento, validación y prueba sean disjuntos (hoy lo cumplen y el test lo comprueba con los valores actuales).
- El rol `pipeline_ml` puede leer y actualizar todas las columnas de `version_modelo` (también lee esa tabla, además de `v_accidentes_activos`): puede reescribir las métricas de versiones viejas.

**Razonado.**

---

## 2. Errores que nos salieron

| ID | Error | Cuándo | Estado |
|---|---|---|---|
| E1 | Con la api caída, la página esperaba ~40 s antes de mostrar el error | Prueba del paso 11 | Corregido |
| E2 | Los errores 422 mostraban el campo pegado («fecha_hecho: no puede…») | Prueba del paso 5 | Corregido |
| E3 | «Mostrar eliminados» mezclaba eliminados y vigentes | Prueba del paso 7 | Corregido |
| E4 | Restaurar ejecutaba al primer clic, sin confirmación | Prueba del paso 8 | Corregido |
| E5 | Primera carga tras reconstruir devolvía error de servidor | Segunda ronda de pruebas | Abierto (R9) |
| E6 | El navegador usó un `api.js` viejo tras el despliegue | Segunda ronda de pruebas | Corregido (R6) |
| E7 | `POST /accidentes` con el campo `origen` devuelve 422 | Prueba directa con `curl` | Comportamiento esperado |

**E1.** Causa: nginx intentaba conectar a una IP caída sin límite corto y el front no cortaba la petición. Corrección: `proxy_connect_timeout 3s` en [nginx.conf](../web/nginx.conf) y timeout de 15 s en [api.js](../web/js/api.js). Reproducir el estado actual: `docker compose stop api`, recargar `localhost:8080`: el error con «Reintentar» sale en ~3 s (la respuesta de nginx es 504; medido 3.0 s). Luego `docker compose start api` y «Reintentar».

**E2.** La API responde `{"detail":"fecha_hecho: no puede ser una fecha futura."}`. El front ahora quita el prefijo y capitaliza: «No puede ser una fecha futura.». Se puede comprobar llamando `Api.crearAccidente(...)` con fecha de mañana desde la consola de `accidentes.html`.

**E3 y E4.** Corregidos en el commit `ccee02a` (parámetro `solo_eliminados` y modal de confirmación); detalle en [pruebas.md](pruebas.md).

**E7.** El esquema de entrada rechaza campos desconocidos y el origen lo fija el servidor (`ENCUESTA` para altas desde la UI). Reproducir (con `$AUTH` de abajo): `curl -s -X POST localhost:8080/api/v1/accidentes -H "$AUTH" -H 'content-type: application/json' -d '{"fecha_hecho":"2026-11-02","id_tipo_robo":4,"id_colonia":4,"forma_accion":"SIN_VIOLENCIA","origen":"ENCUESTA"}'` → 422 «Campo no permitido: origen.» (no crea nada; usar una fecha que no sea futura).

---

## 3. Pendientes

### API y modelo de datos

- [x] Autenticación `/auth/login` y `/auth/me` con JWT, roles y permisos; cerrar los `TODO(JWT)` (R1). **Resuelto el 2026-11-02**, ver R1.
- [x] Límite de intentos de login (5 por minuto, 429) y `bitacora_auditoria` para login (R12). **Resuelto el 2026-11-03.** Siguen pendientes la bitácora de escrituras y el límite de escrituras por usuario de A5.
- [x] Revocación de tokens, cambio de contraseña y contraseñas de ejemplo por entorno (R13, R14). **Resuelto el 2026-11-03**; queda la cookie `HttpOnly` (límite documentado).
- [x] Importación CSV con validación fila por fila y reporte de insertadas y rechazadas. **Resuelto el 2026-11-03** (SC-008 L1: `POST /v1/accidentes/importar-csv` y `GET /v1/lotes`; sin pantalla en el front todavía).
- [ ] `PUT /accidentes/{id}` (solo existe `PATCH`).
- [x] Endpoints de riesgo real que reemplacen los simulados: `/riesgo/ranking`, `/riesgo/mapa`, `/riesgo/colonias/{id}`, `/incidencia/series`, `/modelos/activo`. **Resuelto el 2026-11-03** (SC-005).
- [x] Crear la vista `v_ranking_activo` en una migración Alembic (R5). **Resuelto el 2026-11-03** (`0006`).
- [x] Activar un modelo en la base real: las versiones 34 (`DIA`) y 35 (`SEMANA`, ambas `BASELINE_PROMEDIO`) están activas (consultado el 2026-11-02) y el dashboard muestra su ficha.
- [x] Control de quién activa un modelo (SC-004). **Resuelto el 2026-11-03** en el SC-008 L7: `POST /v1/modelos/activar` (solo `ADMIN_DATOS`, con motivo, en `activacion_modelo` y `bitacora_auditoria`); `pipeline_ml` ya no actualiza `es_activa` y `pipeline.activar` se eliminó (migración `0009`).
- [x] Un modelo que supere al baseline en **día**: SC-012 (memoria larga, D30; confirmado en 2024, D31). Las versiones 87 a 91 están registradas e **inactivas**; activarlas es de `ADMIN_DATOS` (`POST /v1/modelos/activar`). En **semana** ningún candidato cumple D21 (máximo 7 de 12 meses): sigue el baseline.
- [x] Ampliar `version_modelo.version_dataset` a 64 caracteres. **Resuelto el 2026-11-03** (migración `0008`, SC-008 L6); las versiones 34 y 35 conservan sus 30 caracteres.
- [ ] Solicitudes de cambio que salen de la comparación con los prototipos ([pruebas.md](pruebas.md)):
  - Macrozonas por colonia.
  - Variación entre periodos y series históricas por colonia.
  - Predicción desglosada por tipo de robo.
  - Conteos agregados por forma de acción y exportación de registros.
  - Parámetro de búsqueda en el listado.
- [ ] Cartografía validada de colonias (`cartografia_validada`) para habilitar el mapa coroplético.

### Proyecto (módulos del plan)

- [x] ML por lotes (Módulo 3, **implementado**; ver `docs/ml/`): baseline y candidatos, validación con corte temporal, métricas Recall@K, Precision@K, F1 y PR-AUC, predicciones versionadas en `prediccion_riesgo`. El código vive en `pipeline/` (servicio `pipeline`, perfil `batch`).
- [ ] Hallazgos del pipeline: R15, R16, R17, R19 y la seguridad de R20 resueltos el 2026-11-03; falta R18 (SC-008) y los menores de R20.
- [x] Panel colonia-fecha y baseline histórico leyendo `v_accidentes_activos`. **Resuelto** (`pipeline/`).
- [x] Aviso de «resultados pueden estar desactualizados» cuando cambien los datos sin reentrenar. **Resuelto el 2026-11-03** (`datos_modificados_desde_entrenamiento`).
- [x] Guía de interpretación (`docs/guia_interpretacion.md`) y reporte académico (`docs/reporte_academico.md`). **Escritos el 2026-11-03** (SC-010 L4/L6); falta la revisión de la autora.

### Front

- [x] Cabeceras de caché en nginx (R6). **Resuelto el 2026-11-02.**
- [ ] Servir Tailwind y fuentes desde el propio repo, sin CDN (R7).
- [ ] Probar responsive y accesibilidad (no se verificaron; el prototipo tampoco se comparó en el modal de editar).
- [ ] Detalle de un registro por URL (hoy solo existe como modal, por eso el 404 del paso 9 se probó desde la consola).
- [ ] Depurar el catálogo de colonias (R8).

### Front (SC-009)

- [ ] **Teselas de OpenStreetMap:** única petición externa del front; revela la zona consultada y el mapa base muestra nombres de calles (zoom limitado a 15). Para quitarlas, `TESELAS_URL = ""` en `web/js/dashboard.js`. Falta cartografía validada de colonias (coroplético).
- [ ] **Tailwind** se sirve como el runtime del Play CDN copiado (419 KB, avisa en consola que no es para producción). Alternativa: CLI standalone en una etapa de Docker.
- [ ] **Íconos:** el subconjunto de Material Symbols es fijo; todo ícono nuevo se añade a `scripts/regenerar_iconos.sh` y se vuelve a generar (sin eso sale como texto).
- [ ] Pantallas que siguen sin existir: activar un modelo, selector de horizonte (pasos > 1), importar CSV y ver lotes (el panel de comparación es solo lectura).
- [ ] `scripts/prueba_api.sh` no se corrió en el SC-009 (necesita la contraseña de la base real); desde el SC-010 lo corre `scripts/ci.sh` en un stack desechable.

### Calidad y documentación

- [x] Pruebas automatizadas del pipeline (`pytest`, 212 pruebas, contra una base de prueba; R15 resuelto).
- [x] Pruebas automatizadas mínimas de la API (`api/app/tests`, pytest, base `_test`) y humo del front ampliado (R3). **Resuelto el 2026-11-03** (SC-010 L1–L2); CI en `.github/workflows/ci.yml` y `scripts/ci.sh`.
- [x] Actualizar CLAUDE.md: estado del repo y «comandos frecuentes» (R4); crear README.md. **Resuelto el 2026-11-02.**
- [x] Actualizar `docs/ReporteEstadoProyecto.md`. **Resuelto el 2026-11-03** (SC-010 L4).
- [x] Restituir el `.drawio` ausente: `docs/Riesgo_Robos_Leon_Diagramas.drawio`. **Resuelto el 2026-11-03** (SC-010 L4).
- [x] R10 (zona horaria): la API valida contra la fecha de México con UTC-6 fijo. **Resuelto el 2026-11-03.**

---

## 4. Limpieza de datos de prueba

En la BD de desarrollo quedaron registros creados durante las pruebas, todos con origen Encuesta. Hay **cuatro vigentes**: **#56697** y **#56698** (de las pruebas del listado) y **#56767** y **#56768** (fecha 2026-11-02, posteriores al corte de datos; se supone que son de las pruebas del dashboard, sin confirmar). Cuentan en los totales: 56 625 vigentes al 2026-11-02. Hay además decenas de registros de prueba ya eliminados (la mayoría con fecha 2024-10-01).

```bash
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "select id_robo, fecha_hecho from robo_reportado where origen = '"'"'ENCUESTA'"'"' and not eliminado order by 1"'
# 56697|2026-11-02  56698|2026-11-02  56767|2026-11-02  56768|2026-11-02
```

Opciones: eliminarlos desde la UI con un motivo («prueba»), lo que los saca del listado y del análisis pero conserva el historial; o recrear la BD con `docker compose down -v` y levantar de nuevo (borra **todos** los datos del volumen, incluido el seed cargado).
