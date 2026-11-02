# Riesgo Robos en León — Reporte de estado y contexto

Corte: 2 de noviembre de 2026 · rama `feat/estructura-base-docker` (último commit `761e659`) · Fase 1 académica.

Sirve para que una persona o una conversación nueva entienda el proyecto sin leer todo el repo. Hecho a partir de `docs/planProyecto.docx` (v1.1), `CLAUDE.md`, la documentación A3/A4/A5 y el código. **No se levantó ni probó el stack para este reporte**; lo que dice del código se leyó, no se ejecutó.

## 1. Qué es

Plataforma web de apoyo a la decisión para la Secretaría de Seguridad de León, Gto. (propuesta académica simulada). Estima un **índice de riesgo 0–100 de robos reportados por colonia y periodo**, con ranking, mapa y detalle, más un **módulo CRUD de «accidentes»** (en BD: `robo_reportado`) para consultar, crear (encuesta o CSV), modificar y eliminar los datos que alimentan el análisis.

- Autora: Diana Valeria Estrada Alvarez, Ing. en IA, 7.º semestre, Ibero León. Materia: Integración de Aplicaciones de ML (prof. Ricardo Daniel Medrano Cadena).
- Esfuerzo: 70 h en 14 actividades de 5 h (v1.1 subió de 60 a 70 h al agregar el CRUD). Cierre: 13 dic 2026.
- **El plan (`docs/planProyecto.docx`) es la fuente de verdad del alcance.** Si algo no está ahí, se pregunta antes de construirlo.

## 2. Reglas de producto que no se negocian

- Es apoyo a la decisión, no automatiza rondines. El índice es **prioridad relativa, no probabilidad**. Niveles: Bajo <30, Moderado 30–55, Alto 56–70, Muy alto >70. Siempre la advertencia de subregistro y uso responsable.
- Resultados **agregados por colonia**, nunca por domicilio o evento. **No se captura ni muestra calle ni datos personales** (el CSV de la Fiscalía trae `calle`; no debe entrar a la BD).
- `fecha_hecho` sin hora y no puede ser futura. Los CSV se validan fila por fila con reporte de insertadas/rechazadas.
- Roles: `MANDO` solo consulta; `ANALISTA` consulta, crea, modifica y ve historial; `ADMIN_DATOS` además elimina, restaura, ve eliminados, carga histórico, administra alias y activa modelos.
- Los cambios de datos **no reentrenan** el modelo; el tablero avisa que puede estar desactualizado y el responsable decide.

## 3. Arquitectura

Front → Nginx (DMZ) → API FastAPI → PostgreSQL; ETL y ML en red privada.

**Stack fijo:** FastAPI + SQLAlchemy 2 + Pydantic 2 + Alembic; PostgreSQL 16; front HTML/CSS/JS estático servido por nginx (sin framework ni build de Node); Docker Compose con `web`, `api`, `db`. (El plan menciona React/TypeScript, pero se decidió front estático.)

**Decisiones de arquitectura (justificadas en el doc A3/A4/A5):**
1. **El ML corre por lotes, no en la API.** Entrena y valida con corte temporal, escribe predicciones versionadas en `prediccion_riesgo` ligadas a `version_modelo`; la API solo lee. Unidad: colonia-fecha. Si los modelos no superan de forma estable al baseline (promedio histórico/media móvil), se queda el baseline.
2. **Capas con red privada y DMZ.** Solo nginx es visible; BD, ETL y ML viven en la red privada.
3. **Borrado lógico siempre.** `robo_reportado.eliminado` + `historial_robo` (JSONB anterior/nuevo, motivo obligatorio al eliminar). Toda lectura (API, ETL, panel) pasa por la vista `v_accidentes_activos`, nunca por la tabla directa. El dashboard lee `v_ranking_activo` (solo el modelo con `es_activa`).
4. **Origen de registros:** `FISCALIA` (carga histórica), `CSV`, `ENCUESTA`. Encuesta no tiene `id_lote`; CSV/Fiscalía sí (`lote_carga`, `hash_archivo` único para no cargar el mismo archivo dos veces). Todos se tratan igual en panel y modelo.
5. **Catálogos cerrados:** 7 tipos de robo (`tipo_robo.clave`), colonias normalizadas con `colonia_alias`, forma de acción `CON_VIOLENCIA`/`SIN_VIOLENCIA`. `colonia.latitud/longitud` alimentan el mapa de puntos; el coroplético exige `cartografia_validada` (no hay cartografía validada todavía).

**Tablas implementadas (modelos SQLAlchemy):** `rol`, `usuario`, `bitacora_auditoria`, `colonia`, `colonia_alias`, `tipo_robo`, `lote_carga`, `robo_reportado`, `historial_robo`, `version_modelo`, `prediccion_riesgo`. Vista `v_accidentes_activos` creada en la migración inicial; `v_ranking_activo` está definida en el doc A4 (verificar si ya existe en la migración).

**Convenciones:** tablas y campos en español (`robo_reportado`, `id_colonia`, `fecha_hecho`); en UI/API se dice «accidentes». Type hints en todo Python. Cambios de esquema solo por migraciones Alembic. Todo corre en contenedores; nada se instala en el host.

## 4. Qué hay hecho (historial de commits)

| Fecha | Commit | Qué |
|---|---|---|
| 28 oct | `ff64915`, `f498ef1`, `49acb89` | Insumos (plan, prototipo), `CLAUDE.md`, reorganización en `docs/` y `prototipo/` |
| 29 oct | `ba99b19`, `8262e46` | Estructura base Docker Compose (db, api, web); puerto 8000 publicado y `version` en `/health` |
| 29 oct | `739df68` | **Bloque 2:** modelo de datos, migración inicial `0001`, seed |
| 2 nov | `34eefae` | **Bloque 3:** endpoints REST `/api/v1` (colonias, tipos de robo, accidentes) |
| 2 nov | `b7aae4b` | Rol de solo lectura `claude_lector` (migración `0002`) y MCP de PostgreSQL (DBHub) |
| 2 nov | `f8b2a8d`, `761e659` | Deja de versionar `.DS_Store`; regla de verificación contra stack real en `CLAUDE.md` |

**Estado por pieza:**

- **Infra (`docker-compose.yml`)**: `db` (postgres:16, puerto 5433 publicado, healthcheck), `api` (corre `alembic upgrade head` y luego uvicorn con `--reload`), `web` (nginx en 8080). Variables en `.env` (ignorado; ejemplo en `.env.example`). Al cierre de esta sesión los tres contenedores estaban arriba.
- **Modelo y migraciones**: `0001_esquema_inicial` y `0002_rol_lector`. `api/app/seed.py` es idempotente: 7 tipos, 3 roles, 3 usuarios de ejemplo, 12 colonias con coordenadas aproximadas, 1 lote y 12 robos ficticios.
- **API real** (prefijo `/api/v1`; nginx quita `/api`): `GET/POST/PATCH/DELETE /colonias`, `GET /colonias/{id}`, `GET /tipos-robo`, y accidentes: listar con filtros y paginación, detalle, crear (encuesta), `PATCH`, `DELETE` lógico con motivo, restaurar, historial. Errores de negocio y validación en español (`deps.py`). `scripts/prueba_api.sh` es una secuencia repetible de pruebas contra el stack.
- **Riesgo SIMULADO**: `routers/riesgo.py` devuelve un ranking fijo (`/predicciones`, `/modelo/estado`), marcado como simulado. Se reemplaza cuando exista el ML.
- **Front**: `web/index.html` es una copia del prototipo `mapaPrincipal.html` (Tailwind por CDN, datos estáticos, **sin llamadas a la API**). `prototipo/` tiene las maquetas de referencia; no se despliegan.
- **Datos locales**: `datos/2020.csv … 2026.csv` (≈56 mil filas, ene 2020–ago 2026, León) con columnas `delito, municipio, anio, mes_nombre, dia, colonia, calle, forma_accion`. La carpeta está en `.gitignore` y **no se ha cargado a la BD**.
- **MCP**: `.mcp.json` define `postgres` (DBHub en Docker) con el rol de solo lectura `claude_lector` (puerto 5433, contraseña de desarrollo `claude_lector_dev` o `CLAUDE_LECTOR_PASSWORD`). Requiere el stack arriba. Ojo: ese rol ve también `robo_reportado` directo (incluye eliminados); para conteos de vigentes usar `v_accidentes_activos`.

## 5. Qué falta (contra el plan)

**Pendiente de código (diferencias con la API del doc A5, 24 endpoints):**
- **Autenticación y roles**: no hay `/auth/login`, `/auth/me` ni JWT. `usuario_actual` devuelve fijo el admin del seed (`TODO(JWT)` en `deps.py` y `accidentes.py`). Por eso hoy **no se aplican permisos por rol**, ni la restricción de `incluir_eliminados`, eliminar y restaurar.
- **Importación CSV** (`POST /accidentes/importaciones`): no existe; ni validación fila por fila ni reporte. Falta `PUT /accidentes/{id}` (existe solo `PATCH`).
- **Riesgo/modelo real**: `/riesgo/ranking`, `/riesgo/mapa`, `/riesgo/colonias/{id}`, `/incidencia/series`, `/modelos/activo` (con `datos_modificados_desde_entrenamiento`) no existen; hay dos endpoints simulados con otras rutas.
- **Administración**: `/admin/cargas` (carga masiva Fiscalía vía ETL), estado de carga, alias de colonias, activar modelo.
- **Seguridad transversal**: CORS restringido, límite de peticiones, HTTPS/HSTS, bitácora de auditoría de peticiones (la tabla existe; confirmar si ya se escribe).
- **Fuera de A5 pero ya implementado**: `POST/PATCH/DELETE /colonias` (el doc solo define `GET` y alias administrativos). Revisar si se alinea o se documenta.

**Pendiente de proyecto (módulos 1–5 del plan):**
- **ETL / Módulo 1**: limpiar y cargar los 7 CSV a la BD. Hay que normalizar delitos y colonias (los nombres vienen como `SAN FELIPE DE JESUS LEÓN DE LOS ALDAMA GUANAJUATO`), usar `colonia_alias`, **descartar `calle`**, marcar ambiguas como `SIN_COLONIA`/`AMBIGUA`, registrar `lote_carga` con hash, y hacer reporte de calidad. El seed actual son 12 filas de juguete.
- **Panel colonia-fecha / Módulo 2**: tabla sin duplicados, con días en cero, calendario y rezagos 1/7/14/28 y ventanas móviles 7/14 sin fuga de información.
- **ML / Módulo 3**: baseline y al menos dos candidatos (regresión logística, Random Forest, Poisson GLM si procede, XGBoost/gradient boosting), validación temporal, métricas Recall@K, Precision@K, F1, PR-AUC, predicciones versionadas en `prediccion_riesgo`. Etiqueta inicial: colonia en el percentil superior (p. ej. 20 %) de riesgo relativo; umbral final por desempeño. Aún no se decidió dónde vive el código del ML en el repo (la estructura propuesta solo trae `api/`, `web/`, `docs/`, `prototipo/`).
- **Dashboard / Módulo 4**: conectar el front a la API real, mapa de puntos (coroplético solo con cartografía validada), ranking, filtros, panel explicativo.
- **Página «Listado de accidentes» / Módulo 6**: UI inexistente. `prototipo/registrosRobos.html` es referencia, pero hay que alinearlo al plan (ver discrepancias).
- **Reporte y documentación (Módulo 5 / transversales)**: metodología, limitaciones, ética, guía de interpretación, reporte académico final.
- Sin **tests automatizados** ni lint (solo `scripts/prueba_api.sh`).

## 6. Discrepancias y notas conocidas

- `prototipo/registrosRobos.html` dice «Eliminar definitivamente / acción destructiva permanente» y no tiene CSV, historial, roles ni restauración. **El plan exige borrado lógico con motivo; al alinearlo se sigue el plan.**
- `Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md` referencia `Riesgo_Robos_Leon_Diagramas.drawio`, que no está en el repo. `docs/diagramas.pdf` (contexto A1, DAR A2, DER A3) no tiene capa de texto: se lee de forma visual.
- El plan dice React + TypeScript; el stack fijo del repo es front estático. Vale decirlo si el docente lo pregunta.
- La API devuelve 422 por validación (FastAPI); la presentación usa 400 para el mismo caso.
- `schema_riesgo_robos.sql` es la referencia ejecutable del esquema; las migraciones Alembic son lo que realmente crea la BD.

## 7. Reglas de trabajo con Claude Code (`CLAUDE.md`)

- Proponer un plan antes de cualquier cambio que toque más de un archivo y esperar aprobación.
- No agregar dependencias sin preguntar. No instalar nada en el host. Todo debe correr con `docker compose up`.
- **Verificar siempre contra el stack real con docker compose.** Si Docker no está disponible, detenerse y avisar; nada de servidores simulados ni dar una tarea por terminada sin esa verificación.
- Los commits terminan con la línea `Co-Authored-By` de Claude.

**Comandos frecuentes:**

```bash
docker compose up -d --build
docker compose exec api python -m app.seed
docker compose exec api alembic upgrade head
docker compose exec api alembic revision --autogenerate -m "mensaje"
docker compose logs -f api
scripts/prueba_api.sh
```

URLs locales: web `http://localhost:8080`, API directa `http://localhost:8000` (docs en `/docs`), API vía nginx `http://localhost:8080/api/v1`, Postgres `localhost:5433`.

## 8. Siguiente paso sugerido

1. Cargar los datos reales: ETL de `datos/*.csv` a `robo_reportado` (normalización, alias, sin calle, reporte de calidad). Desbloquea panel, baseline y dashboard.
2. En paralelo o enseguida, JWT con roles para cerrar los `TODO(JWT)`.
3. Panel colonia-fecha y baseline histórico, con riesgo real reemplazando los endpoints simulados.
4. Importación CSV del CRUD y la página «Listado de accidentes».

Decisiones abiertas para la autora: dónde vive el código de ETL/ML en el repo, y si `POST/PATCH/DELETE /colonias` se queda o se alinea con A5.
