# Pendientes, riesgos y errores

Estado al 2 de noviembre de 2026, sobre `main` (`98b4808`) con el stack local levantado (`docker compose up`: `web`, `api`, `db`). Los comandos usan `http://localhost:8080` (nginx) y `curl`.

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
| R3 | No hay pruebas automatizadas | Alta | Verificado |
| R4 | Documentación del proyecto desactualizada | Media | Verificado; CLAUDE.md ya actualizado |
| R5 | ~~`v_ranking_activo` no existe en la BD~~ | ~~Media~~ | **Resuelto el 2026-11-03** (migración `0006`) |
| R6 | Caché del navegador sirve JS viejo | Media | Verificado |
| R7 | El front depende de CDN externos | Media | Verificado |
| R8 | Calidad del catálogo de colonias | Media | Verificado |
| R9 | Recrear `web` deja la API caída unos segundos | Media | Verificado (causa sin confirmar) |
| R10 | Validación de «fecha futura» con zona horaria distinta | Baja | Razonado |
| R11 | Timeout de 15 s del front | Baja | Medido |
| R12 | Sin límite de intentos de inicio de sesión | Media | Verificado (nuevo, 2026-11-02) |
| R13 | Los usuarios del seed usan una contraseña por defecto | Media | Verificado (nuevo, 2026-11-02) |
| R14 | Token en `sessionStorage` y sin revocación al cerrar sesión | Baja | Razonado (nuevo, 2026-11-02) |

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

### R3. No hay pruebas automatizadas (Alta)

No existe ningún `test_*.py`, `tests/` ni `pytest.ini`. Lo único repetible es [scripts/prueba_api.sh](../scripts/prueba_api.sh) (solo la API); el front se verificó a mano (ver [pruebas.md](pruebas.md)). Un cambio puede romper reglas de negocio sin que nada lo avise.

**Cómo reproducirlo:** `find . -name "test_*.py" -not -path "./.git/*"` no devuelve nada.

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

### R6. El navegador conserva JS viejo tras un despliegue (Media)

`nginx` envía `ETag` y `Last-Modified` pero no `Cache-Control`, así que el navegador puede reutilizar un `api.js` o `accidentes.js` anterior. En la sesión una pestaña siguió con el `api.js` viejo después de reconstruir `web` y el cambio solo se vio al recargar.

**Cómo reproducirlo**

```bash
curl -sI localhost:8080/js/api.js | grep -i "cache-control\|etag\|last-modified"   # ETag y Last-Modified, sin Cache-Control
```

Con `accidentes.html` abierto, ejecutar `docker compose up -d --build web` tras cambiar `web/js/api.js`, y consultar `api.toString()` en la consola sin recargar: sigue siendo la versión vieja.

**Mitigación pendiente:** `Cache-Control: no-cache` para `*.js` y `*.html` en `nginx.conf`, o nombres de archivo con versión.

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

Al ejecutar `docker compose up -d --build web`, `compose` mostró también `api` recién iniciada («Up 9 seconds»). Durante el arranque (aplica `alembic upgrade head` antes de servir) la primera carga da error. No se confirmó la causa exacta en `docker-compose.yml`.

**Cómo reproducirlo**

```bash
docker compose up -d --build web && curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/api/health
# 502 hasta que la api responde /health (3–10 s); en el navegador aparece «Error del servidor» con «Reintentar»
```

### R10. Validación de «fecha futura» con zona horaria distinta (Baja)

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

A5 pide 5 intentos por minuto por IP en `/auth/login` (429). No está implementado: se pueden probar contraseñas sin freno.

**Cómo reproducirlo**

```bash
for i in $(seq 1 12); do curl -s -o /dev/null -w "%{http_code} " -X POST localhost:8080/api/v1/auth/login -H 'content-type: application/json' -d '{"correo":"admin@ejemplo.mx","password":"incorrecta"}'; done
# 401 401 401 401 401 401 401 401 401 401 401 401   (esperado por A5: 429 desde el sexto)
```

**Mitigación pendiente:** límite por IP y por correo (en nginx con `limit_req`, o en la API); registrar los fallos en `bitacora_auditoria`.

### R13. Los usuarios del seed usan una contraseña por defecto (Media) — nuevo, 2026-11-02

`python -m app.seed` crea `mando@`, `analista@` y `admin@ejemplo.mx` con la contraseña `SEED_PASSWORD`, que si no se define vale un valor por defecto escrito en [seed.py](../api/app/seed.py). Con autenticación real, quien conozca ese valor entra como administrador de datos.

**Cómo reproducirlo:** iniciar sesión con `admin@ejemplo.mx` y el valor por defecto de `SEED_PASSWORD` (línea 18 de `api/app/seed.py`); `scripts/prueba_api.sh` lo hace en su primer bloque.

**Mitigación pendiente:** definir `SEED_PASSWORD` distinta en cualquier entorno que no sea la máquina local, o no cargar los usuarios de ejemplo; flujo para cambiar contraseña.

### R14. Token en `sessionStorage` y sin revocación (Baja) — nuevo, 2026-11-02

El token vive en `sessionStorage` (se pierde al cerrar la pestaña, pero lo puede leer cualquier script de la página) y «Cerrar sesión» solo lo borra del navegador: el token sigue siendo válido hasta cumplir los 30 minutos. El front escapa todo texto de la API, lo que reduce el riesgo de XSS, y la API revisa en cada petición que el usuario siga activo y con su rol vigente.

**Razonado, no reproducido como ataque.** Para ver la parte de revocación: iniciar sesión, copiar `Authorization` de una petición, cerrar sesión y repetir la petición con `curl`; sigue respondiendo 200 hasta que vence.

**Mitigación pendiente:** lista de tokens revocados o cookie `HttpOnly` con CSRF si se quiere cerrar este hueco.

---

## 2. Errores que nos salieron

| ID | Error | Cuándo | Estado |
|---|---|---|---|
| E1 | Con la api caída, la página esperaba ~40 s antes de mostrar el error | Prueba del paso 11 | Corregido |
| E2 | Los errores 422 mostraban el campo pegado («fecha_hecho: no puede…») | Prueba del paso 5 | Corregido |
| E3 | «Mostrar eliminados» mezclaba eliminados y vigentes | Prueba del paso 7 | Corregido |
| E4 | Restaurar ejecutaba al primer clic, sin confirmación | Prueba del paso 8 | Corregido |
| E5 | Primera carga tras reconstruir devolvía error de servidor | Segunda ronda de pruebas | Abierto (R9) |
| E6 | El navegador usó un `api.js` viejo tras el despliegue | Segunda ronda de pruebas | Abierto (R6) |
| E7 | `POST /accidentes` con el campo `origen` devuelve 422 | Prueba directa con `curl` | Comportamiento esperado |

**E1.** Causa: nginx intentaba conectar a una IP caída sin límite corto y el front no cortaba la petición. Corrección: `proxy_connect_timeout 3s` en [nginx.conf](../web/nginx.conf) y timeout de 15 s en [api.js](../web/js/api.js). Reproducir el estado actual: `docker compose stop api`, recargar `localhost:8080`: el error con «Reintentar» sale en ~3 s (la respuesta de nginx es 504; medido 3.0 s). Luego `docker compose start api` y «Reintentar».

**E2.** La API responde `{"detail":"fecha_hecho: no puede ser una fecha futura."}`. El front ahora quita el prefijo y capitaliza: «No puede ser una fecha futura.». Se puede comprobar llamando `Api.crearAccidente(...)` con fecha de mañana desde la consola de `accidentes.html`.

**E3 y E4.** Corregidos en el commit `ccee02a` (parámetro `solo_eliminados` y modal de confirmación); detalle en [pruebas.md](pruebas.md).

**E7.** El esquema de entrada rechaza campos desconocidos y el origen lo fija el servidor (`ENCUESTA` para altas desde la UI). Reproducir (con `$AUTH` de abajo): `curl -s -X POST localhost:8080/api/v1/accidentes -H "$AUTH" -H 'content-type: application/json' -d '{"fecha_hecho":"2026-11-02","id_tipo_robo":4,"id_colonia":4,"forma_accion":"SIN_VIOLENCIA","origen":"ENCUESTA"}'` → 422 «Campo no permitido: origen.» (no crea nada; usar una fecha que no sea futura).

---

## 3. Pendientes

### API y modelo de datos

- [x] Autenticación `/auth/login` y `/auth/me` con JWT, roles y permisos; cerrar los `TODO(JWT)` (R1). **Resuelto el 2026-11-02**, ver R1.
- [ ] Límite de intentos de login (5 por minuto por IP, 429) y `bitacora_auditoria` para login y escrituras (R12). Límite de escrituras por usuario de A5.
- [ ] Revocación de tokens, cambio de contraseña y contraseñas de ejemplo por entorno (R13, R14).
- [ ] Importación CSV (`POST /accidentes/importaciones`) con validación fila por fila y reporte de insertadas y rechazadas. Falta también `PUT /accidentes/{id}` (solo existe `PATCH`).
- [x] Endpoints de riesgo real que reemplacen los simulados: `/riesgo/ranking`, `/riesgo/mapa`, `/riesgo/colonias/{id}`, `/incidencia/series`, `/modelos/activo`. **Resuelto el 2026-11-03** (SC-005).
- [x] Crear la vista `v_ranking_activo` en una migración Alembic (R5). **Resuelto el 2026-11-03** (`0006`).
- [ ] Activar un modelo en la base real: las versiones 34 (`DIA`) y 35 (`SEMANA`) existen pero están inactivas, y el dashboard muestra «No hay un modelo activo». Hoy se activan con `pipeline.activar`, sin autenticación ni bitácora (SC-004).
- [ ] Ampliar `version_modelo.version_dataset` a 64 caracteres: hoy guarda los primeros 30 del hash; el completo está en `hiperparametros.hash_dataset`.
- [ ] Solicitudes de cambio que salen de la comparación con los prototipos ([pruebas.md](pruebas.md)):
  - Macrozonas por colonia.
  - Variación entre periodos y series históricas por colonia.
  - Predicción desglosada por tipo de robo.
  - Conteos agregados por forma de acción y exportación de registros.
  - Parámetro de búsqueda en el listado.
- [ ] Cartografía validada de colonias (`cartografia_validada`) para habilitar el mapa coroplético.

### Proyecto (módulos del plan)

- [x] ML por lotes (Módulo 3, **implementado**; ver `docs/ml/`): baseline y candidatos, validación con corte temporal, métricas Recall@K, Precision@K, F1 y PR-AUC, predicciones versionadas en `prediccion_riesgo`. Aún no se decide dónde vive el código del ML en el repo.
- [x] Panel colonia-fecha y baseline histórico leyendo `v_accidentes_activos`. **Resuelto** (`pipeline/`).
- [x] Aviso de «resultados pueden estar desactualizados» cuando cambien los datos sin reentrenar. **Resuelto el 2026-11-03** (`datos_modificados_desde_entrenamiento`).
- [ ] Reporte académico final: metodología, limitaciones, ética y guía de interpretación.

### Front

- [ ] Cabeceras de caché en nginx (R6).
- [ ] Servir Tailwind y fuentes desde el propio repo, sin CDN (R7).
- [ ] Probar responsive y accesibilidad (no se verificaron; el prototipo tampoco se comparó en el modal de editar).
- [ ] Detalle de un registro por URL (hoy solo existe como modal, por eso el 404 del paso 9 se probó desde la consola).
- [ ] Depurar el catálogo de colonias (R8).

### Calidad y documentación

- [ ] Pruebas automatizadas mínimas: API (reglas de fecha, borrado lógico, historial) y un humo del front (R3).
- [x] Actualizar CLAUDE.md: estado del repo y «comandos frecuentes» (R4).
- [ ] Actualizar `docs/ReporteEstadoProyecto.md` (dice que el ETL no se ha cargado y que el front es el prototipo).
- [ ] Restituir o eliminar la referencia al `.drawio` ausente.
- [ ] Revisar R10 (zona horaria) y decidir si la API valida contra `America/Mexico_City`.

---

## 4. Limpieza de datos de prueba

En la BD de desarrollo quedaron registros creados durante las pruebas, ambos con origen Encuesta y vigentes: **#56697** y **#56698**. Cuentan en los totales (56 623 vigentes al cierre de las pruebas).

```bash
curl -s -H "$AUTH" "localhost:8080/api/v1/accidentes?origen=ENCUESTA&page_size=5" | python3 -c "import sys,json;print([(i['id_robo'],i['eliminado']) for i in json.load(sys.stdin)['items']])"
# [(56698, False), (56697, False)]
```

Opciones: eliminarlos desde la UI con un motivo («prueba»), lo que los saca del listado y del análisis pero conserva el historial; o recrear la BD con `docker compose down -v` y levantar de nuevo (borra **todos** los datos del volumen, incluido el seed cargado).
