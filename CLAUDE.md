# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Resumen del proyecto

«Riesgo Robos en León»: plataforma web que estima un índice de riesgo de robos reportados por colonia y periodo, con ranking, mapa y un módulo CRUD de accidentes. Es un proyecto académico (Fase 1). **El plan en `docs/planProyecto.docx` es la fuente de verdad del alcance**; si algo no está ahí, pregunta antes de construirlo.

## Stack fijo

- API: FastAPI + SQLAlchemy 2 + Pydantic 2 + Alembic (Python con type hints).
- Base de datos: PostgreSQL 16.
- Front: HTML/CSS/JS estático servido por nginx (sin framework ni build de Node).
- Orquestación: Docker Compose con los servicios `web` (nginx), `api` y `db`.

## Estructura de carpetas

```
api/         # FastAPI: app/ (routers, models, schemas, seed, etl/), alembic/, Dockerfile
web/         # front estático: login.html, index.html, accidentes.html, js/, css/compartido.css, vendor/ (Tailwind, fuentes y Leaflet locales) + nginx.conf + Dockerfile
pipeline/    # ML por lotes (perfil batch): pipeline/ (paquete), tests/, artefactos/ (en .gitignore), Dockerfile
docs/        # plan, diagramas, ReporteEstadoProyecto, pruebas.md (+ pruebas/), pruebasPredictivo.md (+ pruebas/predictivo/), pendientes.md,
             # reglas_negocio.md y solicitudes_cambio.md; docs/ml/ decisiones y reportes del modelo (se escriben desde el contenedor)
prototipo/   # maquetas HTML de referencia visual; no se despliegan
scripts/     # ci.sh (todo en stack aislado), prueba_api.sh, prueba_riesgo.sh, prueba_front.sh (smoke del front), regenerar_iconos.sh y datos_prueba_riesgo.sql (predicciones sintéticas para la base de prueba)
datos/       # colonias.csv, alias.csv (opcional) y 20XX.csv de la Fiscalía para el ETL; en .gitignore, no viajan en git
.env.example # variables de .env (no se sube .env); docker-compose.yml, .mcp.json
```

`web/` también trae `nginx.test.conf` (`web_test`, perfil `test`).

**Datos del ETL:** `datos/` está en `.gitignore`; tras clonar hay que copiar ahí `colonias.csv`, los `20XX.csv` (y `alias.csv` si existe). Compose lo monta en `/app/datos` de `api` (`DATOS_DIR`); sin `colonias.csv` o sin ningún `20XX.csv` el ETL termina con «Faltan archivos». Después: `docker compose exec api python -m app.seed` y `python -m app.etl.cargar`.
```

## Convenciones

- Tablas y campos en español, tal como en el plan y en `schema_riesgo_robos.sql` (`robo_reportado`, `id_colonia`, `fecha_hecho`...). Los modelos SQLAlchemy y los esquemas Pydantic conservan esos nombres.
- Python con type hints en todo el código. Cambios de esquema solo vía migraciones Alembic, nunca editando la BD a mano.

## Reglas de trabajo

- Propón un plan antes de cualquier cambio que toque más de un archivo y espera aprobación.
- No agregues dependencias sin preguntar.
- Todo debe correr con `docker compose up`.
- No instales nada en la máquina host (ni pip, ni npm, ni Postgres): todo corre dentro de contenedores.
- Verificar siempre contra el stack real con docker compose. Si Docker no está disponible, detente y avísame; no uses servidores simulados ni des una tarea por terminada sin esa verificación.
- El front no inventa endpoints, roles ni datos: si algo no existe en la API, se quita de la pantalla y se registra como pendiente o solicitud de cambio.
- Toda pantalla que muestre riesgo indica qué modelo activo lo estima (nombre, fecha de entrenamiento, datos hasta qué fecha), distingue lo estimado de lo histórico y avisa si no hay modelo activo o si los datos cambiaron después de entrenar.
- El front nunca muestra calle ni datos personales, y todo texto que viene de la API se escapa antes de insertarlo en el HTML.

## Reglas del pipeline

El ML vive en `pipeline/` y corre por lotes (servicio `pipeline` bajo el perfil `batch`: no arranca con `docker compose up`; es la única excepción a «todo corre con `docker compose up`»). Decisiones y motivos en `docs/ml/decisiones.md`.

- Lee los registros **solo** de `v_accidentes_activos` y las coordenadas de `v_colonia_vecindad` (0008); escribe **solo** en `version_modelo`, `prediccion_riesgo` y `corrida_pipeline` (solo `INSERT`: el registro de corridas no se reescribe; también lee `version_modelo` para reutilizar versiones). Desde la `0009` no actualiza `es_activa`: activar es de la API (`POST /v1/modelos/activar`, `ADMIN_DATOS`). Usa el rol `pipeline_ml` (migración `0004`: `SELECT` en la vista y `SELECT, INSERT, UPDATE` en esas dos tablas; desde la `0007`, en `version_modelo` solo `UPDATE (es_activa)`), nunca el de la API.
- Nunca se usan datos posteriores a la fecha que se predice (predecir D con datos hasta D-1; semana W con datos hasta el domingo anterior).
- Toda corrida fija la semilla y guarda el hash del dataset.
- Las pruebas del pipeline usan datos sintéticos y **nunca la BD real** (R15): `tests/conftest.py` sustituye `DATABASE_URL` por `TEST_DATABASE_URL` (`riesgo_robos_test`, que crea `scripts/prueba_riesgo.sh`; córrelo antes) y se niega a correr si la base no termina en `_test`. Las que escriben lo hacen en una transacción que se deshace.
- Todos los módulos reciben `granularidad` (`dia` o `semana` ISO, de lunes a domingo; `config.GRANULARIDADES`), las pruebas se parametrizan con ambas y cada reporte de `docs/ml/` lleva un apartado por granularidad.
- No agregues dependencias a `pipeline/requirements.txt` sin preguntar. El pipeline no importa nada de `api/`.

## Comandos frecuentes

```bash
scripts/ci.sh                       # TODAS las pruebas en un stack aislado (proyecto robos_ci); lo usa .github/workflows/ci.yml
docker compose --profile test run --rm -e SEED_PASSWORD api_test python -m pytest app/tests   # pruebas de la API (base _test; antes corre scripts/prueba_riesgo.sh)
docker compose up -d --build        # levantar web, api y db (front en :8080, api directa en :8000, db en :5433)
docker compose down                 # detener (agrega -v para borrar el volumen de la BD)
docker compose logs -f api          # logs de un servicio (api, web o db)
docker compose exec api alembic revision --autogenerate -m "mensaje"   # nueva migración
docker compose exec api alembic upgrade head                          # aplicar migraciones (api ya lo hace al arrancar)
docker compose exec api python -m app.seed                            # datos de ejemplo y usuario de desarrollo
docker compose exec api python -m app.etl.cargar                      # ETL de datos/*.csv (repetible)
docker compose exec db psql -U <usuario> -d <base>                    # consola SQL
scripts/prueba_api.sh                                                  # pruebas de la API vía nginx
scripts/prueba_riesgo.sh                                               # endpoints de riesgo con predicciones sintéticas (base de prueba, perfil test)
docker compose run --rm pipeline python -m pipeline.<módulo>          # ML por lotes (perfil batch)
docker compose run --rm pipeline python -m pytest                     # pruebas del pipeline (datos sintéticos, base riesgo_robos_test; antes corre scripts/prueba_riesgo.sh)
```

Pipeline, en orden (todos con `docker compose run --rm pipeline python -m pipeline.<módulo>`; `panel`, `evaluar` y `predecir` aceptan `--hasta YYYY-MM-DD`; con `--granularidad dia|semana` donde se indica):

```bash
docker compose run --rm pipeline python -m pipeline.panel --granularidad dia   # 1. panel colonia-periodo desde v_accidentes_activos; imprime el reporte y el hash del dataset
docker compose run --rm pipeline python -m pipeline.diagnostico                # (opcional) dispersión y positivos -> docs/ml/diagnostico_dispersion.md
docker compose run --rm pipeline python -m pipeline.reporte                    # 2. baselines en validación -> docs/ml/reporte_baseline.md
docker compose run --rm pipeline python -m pipeline.modelos                    # 3. rejilla de candidatos por grupo de horizonte (config.GRUPOS_HORIZONTE; --granularidad y --grupo a-b limitan) -> docs/ml/reporte_modelos.md y artefactos/oficial_<granularidad>[_<grupo>].json
docker compose run --rm pipeline python -m pipeline.predecir                   # 4. por grupo: reentrena el oficial, mide la prueba una vez, registra la versión (inactiva) y las predicciones por paso -> docs/ml/reporte_final.md
# 5. activar ya no es del pipeline (SC-008 L7): POST /api/v1/modelos/activar {id_corrida, motivo} (solo ADMIN_DATOS); GET /api/v1/modelos lista los juegos
```

`predecir` sin `--modelo` lee `artefactos/oficial_<granularidad>.json`, que escribe `pipeline.modelos`: corre el paso 3 antes. `evaluar --granularidad` imprime las métricas de baselines en validación sin escribir nada.

- La `api` monta `api/app` y recarga sola con cada cambio de código. El front **no** se monta: tras editar `web/`, corre `docker compose up -d --build --no-deps web` y recarga la página (el navegador puede conservar el JS anterior).
- Recrear `web` sin `--no-deps` reconstruye y recrea también `api` (R9): usa siempre `--no-deps`. `api` tiene `healthcheck` y `web` espera a que esté sana.
- Variables de `.env` (no se sube a git): `POSTGRES_PASSWORD` y **`JWT_SECRET`** (mínimo 32 caracteres; p. ej. `openssl rand -hex 32`) son obligatorias; sin `JWT_SECRET` compose falla y la API no arranca. **`PIPELINE_ML_PASSWORD`** (8-64 caracteres; p. ej. `openssl rand -hex 16`) también es obligatoria: la migración `0004` crea con ella el rol `pipeline_ml`. Con una clave nueva se invalidan las sesiones abiertas.
- Usuarios de ejemplo (`python -m app.seed`): `mando@ejemplo.mx`, `analista@ejemplo.mx` y `admin@ejemplo.mx`, todos con la contraseña `SEED_PASSWORD`, **obligatoria** (R13): el seed no corre sin ella, con menos de 8 caracteres ni con «dev-cambiar». Ponla en `.env` y exporta la misma en la shell para `scripts/prueba_api.sh`. Cada usuario puede cambiarla con `POST /v1/auth/cambiar-password`.
- `scripts/prueba_api.sh` inicia sesión con esos tres usuarios y comprueba 401/403/200 por rol además del CRUD. Es la prueba de regresión de la autenticación; córrela tras cualquier cambio de la API.

## MCP de base de datos

`.mcp.json` define el servidor `postgres` (DBHub en Docker: `docker run -i --rm bytebase/dbhub`, sin `npx`). Se conecta a `host.docker.internal:5433` con el rol `claude_lector` (migración `0002`).

- **El stack debe estar levantado** (`docker compose up -d`) para que el MCP funcione: usa el puerto 5433 publicado por `db` y el rol lo crea `alembic upgrade head` al arrancar `api`. Hace falta Docker Desktop (Windows/Mac) corriendo. Tras crear o editar `.mcp.json`, reinicia la sesión y aprueba el servidor.
- Rol de solo lectura: `SELECT` sobre las tablas y `v_accidentes_activos`, sin `hash_password`. Contraseña de desarrollo por defecto `claude_lector_dev`, sobrescribible con `CLAUDE_LECTOR_PASSWORD` (compose y `.mcp.json` la leen; Claude Code no lee `.env`, expórtala en la shell).
- Ojo: el rol también ve `robo_reportado` directo, o sea registros eliminados. Para conteos de vigentes consulta `v_accidentes_activos`.

## Estado del repo

Proyecto académico en español («Riesgo Robos en León»): plataforma de apoyo a la decisión que estima un índice de riesgo de robos reportados por colonia y periodo, más un módulo CRUD de «accidentes» (robos reportados).

**Ya implementado y verificado contra el stack real:**
- Stack con Docker Compose (`web`, `api`, `db`), modelo de datos, migraciones `0001` (esquema), `0002` (rol lector), `0003` (SC-001, `requiere_verificacion`), `0004` (rol `pipeline_ml`), `0005` (versiones de modelo y predicciones) `0006` (vista `v_ranking_activo` y una versión activa por horizonte), `0007` (R20: `pipeline_ml` solo actualiza `version_modelo.es_activa`) y seed.
- API `/api/v1`: colonias, tipos de robo, accidentes (listar con filtros y paginación, detalle, crear por encuesta, `PATCH`, borrado lógico con motivo, restaurar, historial) y riesgo. El listado acepta `incluir_eliminados` y `solo_eliminados`.
- **Autenticación y roles (desde 2026-11-02):** `POST /v1/auth/login` y `GET /v1/auth/me`; JWT HS256 de 30 min (PyJWT; contraseñas con scrypt). Todas las rutas exigen `Authorization: Bearer <token>` salvo `/auth/login` y `/health`; 401 sin sesión, 403 sin permiso. El rol se lee de la BD en cada petición. Permisos como en la matriz de A5: `MANDO` consulta; `ANALISTA` además crea, modifica y ve historial; `ADMIN_DATOS` además elimina, restaura y ve eliminados (`incluir_eliminados`/`solo_eliminados`) y escribe en colonias. El historial guarda al usuario que actuó. Código en `api/app/seguridad.py`, `deps.py` (`usuario_actual`, `requerir`, `exigir_rol`) y `routers/auth.py`.
- **SC-001 (marca «requiere verificación», 2026-11-02):** `robo_reportado.requiere_verificacion` (informativa, no afecta riesgo ni modelo). Se pone al crear o modificar, se filtra en `GET /accidentes?requiere_verificacion=` y se ve en `accidentes.html`. Las solicitudes de cambio viven en `docs/solicitudes_cambio.md`.
- ETL de la Fiscalía (`api/app/etl/cargar.py`): ~56 mil registros (ene 2020–ago 2026), sin calle, colonias normalizadas con alias.
- Front real conectado a la API: inicio de sesión (`login.html`; sin sesión, las demás páginas llevan al login), mapa de puntos con ranking y detalle (`index.html`) y listado de accidentes con filtros, alta, modificación, baja con motivo, «Solo eliminados», restaurar con confirmación e historial (`accidentes.html`). Los botones se ocultan según el rol; la API es quien impone el permiso. Estados de carga y de error con «Reintentar». En `index.html` (≥ 1024 px) los paneles de ranking y de detalle se redimensionan arrastrando el separador, con flechas (Mayús = paso grande) o doble clic para restablecer; el mapa conserva al menos 320 px y las medidas se recuerdan en `localStorage` (lógica en `dashboard.js`, variables CSS `--w-ranking` y `--w-detalle`). El encabezado de `accidentes.html` envuelve en celular y solo es pegajoso desde `md`.

- **Riesgo del modelo activo (SC-005, 2026-11-03):** `GET /riesgo/ranking`, `/riesgo/mapa`, `/riesgo/colonias/{id}` (con `granularidad=dia|semana`, por defecto `dia`), `GET /incidencia/series` y `GET /modelos/activo` (los modelos activos, cada uno con su bandera `datos_modificados_desde_entrenamiento`). Leen `v_ranking_activo` y `v_accidentes_activos`; sin modelo o sin predicciones responden 404 en español. `/predicciones` y `/modelo/estado` (simulados) ya no existen. El dashboard muestra la ficha del modelo, el selector Día/Semana y distingue lo estimado de lo histórico. Pruebas: `scripts/prueba_riesgo.sh` (base `riesgo_robos_test`, `api_test` en :8001 y `web_test` en :8081, perfil `test`). Una versión activa por horizonte (`pipeline.activar`).

- **SC-008 (2026-11-03/04, rama `feat/sc-008-multihorizonte`; evidencia en `docs/sc008_evidencia.md`, decisiones D23–D29):** corte dinámico de la prueba y universo de colonias por entrenamiento (R18); modelos directos por grupo de horizonte (día `1, 2-7, 8-14, 15-28, 29-70`; semana `1, 2-3, 4-6, 7-10`, `config.GRUPOS_HORIZONTE`) con 2 pasos de muestra y rejilla corta de HGB en los grupos de varios pasos, D21 intacta; variables de calendario y vecindad (`ampliadas=True`, solo en pruebas hasta que D21 las respalde); `corrida_pipeline` (0008) con una fila por corrida; gobierno de activar (0009: `activacion_modelo`, `GET /v1/modelos`, `POST /v1/modelos/activar`, `GET /v1/modelos/activaciones`; `pipeline.activar` ya no existe); `prediccion_riesgo.pasos` (0010) y `pasos` (1 por defecto) en `/riesgo/*`; `POST /v1/accidentes/importar-csv` (`text/csv`, hasta 1 MB, hash único por archivo) y `GET /v1/lotes`. **Sin pantalla en el front** para nada de esto (selector de horizonte, activar, importar). Verificado con la base de prueba (`scripts/prueba_riesgo.sh`, 348 comprobaciones; `pytest` 337); en la base real están aplicadas `0008`–`0010` y siguen activas las versiones 34 y 35. **No se corrió `modelos` en los grupos de día ni `predecir` por grupo contra la base real, ni hay datos de septiembre cargados.**

- **SC-009 (2026-11-03, rama `feat/sc-009-front`; evidencia y capturas en `docs/sc009_evidencia.md`):** el front sirve Tailwind, fuentes y Leaflet desde `web/vendor/`; el mapa es Leaflet con un círculo por colonia (tamaño y color por índice, borde punteado = estimado) sobre teselas de OpenStreetMap (`TESELAS_URL` en `dashboard.js`; vacío = fondo liso; zoom máximo 15). `index.html` tiene dashboard general (`GET /v1/riesgo/resumen`) y dashboard de colonia (`#colonia=ID`; su disposición cambió en SC-011), calendario que marca la semana lunes–domingo (`js/calendario.js`), panel «Comparar modelos» (retirado del front en SC-011; `GET /v1/modelos` sigue en la API), insignia de entrenamiento (`insigniaModelo` en `util.js`) y `.btn-encabezado` compartido (`css/compartido.css`). Pruebas: `scripts/prueba_front.sh` (48) y `scripts/prueba_riesgo.sh` (385). Sin pantalla de activar modelo ni selector de pasos.

**Todavía no existe:**
- **Un modelo mejor que el baseline:** en la base real las versiones 34 (`DIA`) y 35 (`SEMANA`) están **activas** (consultado el 2026-11-02) y son `BASELINE_PROMEDIO` (la media móvil; ningún candidato cumplió D21), con datos hasta 2026-08-31. El riesgo del dashboard sale de ellas, no de datos simulados.
- **Pruebas del pipeline contra una base de prueba (R15, 2026-11-03):** `python -m pytest` da 194 pasadas contra `riesgo_robos_test`; ya no tocan la base real.
- **Pendientes del pipeline:** R16, R17 y R19 se corrigieron en el SC-007 (hash sin `etiqueta` y con nombres de columna, `hash_algoritmo` 2 en `hiperparametros` y reconocimiento del hash anterior; la prueba solo se mide para el modelo de `oficial_<g>.json`; semilla en todos los reportes y hash y semilla en `oficial_<g>.json`, y `predecir` se niega a usar una decisión tomada con otros datos). Siguen abiertos el universo de colonias con todo el historial, incluida la prueba (R18, SC-008) y los menores de R20 que no son de seguridad.
- **Endurecimiento de la autenticación** (ver R12–R14 en `docs/pendientes.md`): límite de intentos de login, `bitacora_auditoria`, revocación de tokens y cambio de contraseña.
- `PUT` de accidentes, cartografía validada ni lint.

- **SC-010 (2026-11-03, rama `feat/sc-010-cierre`, candidato a v1.0; la etiqueta `v1.0` la crea el usuario cuando confirme todo en verde):** `pytest` de la API en `api/app/tests` (14, base `_test`; `pytest` y `httpx` en `api/requirements.txt`), `scripts/prueba_front.sh` ampliado (55), `scripts/ci.sh` + `.github/workflows/ci.yml`, `docs/Riesgo_Robos_Leon_Diagramas.drawio`, `docs/guia_interpretacion.md`, `docs/reporte_academico.md` y `docs/ReporteEstadoProyecto.md` reescrito. Cifras al 2026-11-03: `pytest` pipeline 337, `prueba_riesgo.sh` 385.

**Documentos de estado (léelos antes de planear trabajo nuevo):** `docs/pendientes.md` (riesgos con pasos para reproducirlos, errores y pendientes), `docs/pruebas.md` (recorrido de 11 pasos con capturas y comparación prototipo vs real) y `docs/ReporteEstadoProyecto.md` (contexto general, anterior a la API y al front actuales).

- `docs/planProyecto.docx`: plan y propuesta técnica (alcance Fase 1, indicadores, módulo de IA, riesgos, ética). Fuente de verdad funcional. `docs/diagramas.pdf`: diagramas de contexto (A1), DAR (A2) y DER (A3); es un PDF sin capa de texto, léelo de forma visual.
- `Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md`: diccionario de datos, objetos de BD y diseño de la API REST (FastAPI, prefijo `/api/v1`, JWT). **Parte de la API está obsoleta** (rutas `PUT /accidentes`, `/admin/...`, `PATCH /modelos`, CSV multipart de 5 MB, argon2): la fuente de verdad de los endpoints es `/openapi.json`; el diccionario vigente de la entrega del parcial está en `entrega_2p/02_Datos/DDA.md` (carpeta local, no versionada).
- `schema_riesgo_robos.sql`: esquema PostgreSQL 16 ejecutable (tablas, CHECKs, 2 índices, 2 vistas). Referencia del modelo de datos; se prueba dentro del contenedor `db`, no con un `psql` del host.
- `prototipo/`: `mapaPrincipal.html` (mapa/ranking/detalle de colonia) y `registrosRobos.html` (Consultar/Crear/Editar/Eliminar). HTML autocontenido con Tailwind por CDN y Google Fonts; se abre directo en el navegador. Los datos son estáticos de ejemplo, sin llamadas a API. Son referencia visual: las pantallas reales ya existen en `web/` y difieren a propósito (ver «Discrepancias conocidas»).
- `web/`: front real. Sirve Tailwind (3.4.17, runtime del Play CDN), Plus Jakarta Sans, un subconjunto de Material Symbols y Leaflet 1.9.4 desde `web/vendor/` (SC-009); solo las teselas de OpenStreetMap se piden fuera. Un ícono nuevo exige añadirlo a `scripts/regenerar_iconos.sh` y correrlo. `js/api.js` (cliente: token Bearer, timeout de 15 s, errores en español, 401 → login), `js/auth.js` (sesión en `sessionStorage` y permisos por rol), `js/util.js`, `js/login.js`, `js/dashboard.js` y `js/accidentes.js`.

## Entrega del parcial (2P): arranque y datos de ejemplo

- **Un solo comando:** `cp .env.example .env` y `docker compose up --build`. El servicio `api` ejecuta, en orden, `alembic upgrade head`, `python -m app.seed --usuarios` (roles y 3 usuarios de ejemplo), `python -m app.cargar_demo` y `uvicorn`. `healthcheck` con `start_period` de 120 s por la carga. (`.env.example` de la carpeta de entrega trae valores de desarrollo válidos; el de la raíz del repo no se tocó.)
- **Datos de ejemplo reales ya procesados** en `db/datos_demo/*.csv.gz` (~56 mil robos por colonia y fecha, **sin calle**, 1 118 colonias, predicciones del modelo activo). `app.cargar_demo` solo carga si `robo_reportado` está vacía. No viajan `usuario`, `historial_robo` ni `activacion_modelo`. Los CSV crudos de `datos/` (con calle) no se entregan. Para regenerarlos: `COPY (SELECT ...) TO STDOUT WITH CSV HEADER` por tabla, filtrando `robo_reportado` a `origen='FISCALIA' AND NOT eliminado`.
- **Swagger (`/docs`) y CORS:** todos los endpoints llevan `summary`, `description`, `responses` y ejemplos (`api/app/docs_api.py`, `schemas.py`). CORS con orígenes explícitos desde `CORS_ORIGINS` (por defecto `http://localhost:8080,http://localhost:8000`), nunca `*`.
- `seed --usuarios` crea solo roles y usuarios; el seed completo (sin bandera) sigue creando las 12 colonias ficticias para las pruebas.

## Arquitectura (objetivo, definida en los docs; lo no implementado se indica en «Estado del repo»)

Front end → Nginx (DMZ) → API FastAPI → PostgreSQL, con ETL y módulo de ML en red privada. Decisiones que cruzan varios archivos:

- **El ML corre por lotes, no en la API.** Entrena y valida con corte temporal (sin mezclar futuro y pasado), escribe predicciones versionadas en `prediccion_riesgo` ligadas a `version_modelo`; la API solo lee. Unidad de modelado: colonia-fecha. Si los modelos no superan de forma estable al baseline (promedio histórico/media móvil), se queda el baseline.
- **Borrado lógico siempre.** `robo_reportado.eliminado` + `historial_robo` (JSONB de valores anteriores/nuevos, motivo obligatorio al eliminar). Toda lectura (API, ETL, panel colonia-fecha) debe pasar por `v_accidentes_activos`, nunca por la tabla directa. El dashboard lee `v_ranking_activo` (solo el modelo con `es_activa`).
- **Origen de registros:** `FISCALIA` (carga histórica masiva), `CSV` y `ENCUESTA`. Encuesta no tiene `id_lote`; CSV/Fiscalía sí (`lote_carga`, con `hash_archivo` único para no cargar el mismo archivo dos veces). Todos se tratan igual en panel y modelo.
- **Los cambios de datos no reentrenan el modelo.** El tablero solo avisa que los resultados pueden estar desactualizados; el responsable decide cuándo reentrenar.
- **Catálogos cerrados:** 7 tipos de robo (`tipo_robo.clave`), colonias normalizadas con `colonia_alias`, forma de acción `CON_VIOLENCIA`/`SIN_VIOLENCIA`. `colonia.latitud/longitud` alimentan el mapa de puntos; el coroplético exige `cartografia_validada`.

## Reglas de negocio a respetar

- Roles: `MANDO` solo consulta; `ANALISTA` consulta, crea, modifica y ve historial; `ADMIN_DATOS` además elimina, restaura y ve eliminados.
- No capturar ni mostrar calle ni datos personales; resultados agregados por colonia, nunca por domicilio o evento.
- Índice de riesgo 0–100 = prioridad relativa, no probabilidad. Niveles: Bajo <30, Moderado 30–55, Alto 56–70, Muy alto >70. Mantener la advertencia de subregistro y uso responsable.
- `fecha_hecho` sin hora y no puede ser futura; CSV se valida fila por fila con reporte de insertadas/rechazadas.

## Discrepancias conocidas

- `registrosRobos.html` presenta «Eliminar definitivamente / acción destructiva permanente» y no tiene CSV, historial, roles ni restauración; el plan exige borrado lógico con motivo. Al alinear el prototipo, sigue el plan. La pantalla real ya sigue el plan.
- Las pantallas reales difieren de los prototipos por reglas del proyecto o por falta de API (macrozonas, variación entre periodos, series históricas, desglose por tipo, resumen y exportación de registros). Cada diferencia y su decisión (esperada, corregida o descartada) están en `docs/pruebas.md`; no se agregan al front sin que exista el endpoint.
- `Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md` referencia `Riesgo_Robos_Leon_Diagramas.drawio`, que no está en el repo.
- El front limita `fecha_hecho` a la fecha local del navegador y la API usa `date.today()` en UTC; ver R10 en `docs/pendientes.md`.
- En UI/API se dice «accidentes»; en BD el término es `robo_reportado`.

- **SC-011 (2026-11-04, rama `feat/sc-011-modelos`; ver `docs/solicitudes_cambio.md`):** `index.html` siempre con tres columnas; el panel derecho es «Resumen del periodo» (predicción + histórico de los últimos 30 días con datos, `GET /v1/incidencia/resumen`) sin colonia y «Detalle de la colonia» con ella (botón «Resumen del periodo» y Esc para volver). Día y Semana comparten el calendario de `js/calendario.js`. Sin botón «Comparar modelos» (ni `js/modelos.js`), sin «Mayor riesgo estimado» en la predicción, sin franja `resumenGeneral`, sin botón de volver en el encabezado y sin `<input type="date">`.
