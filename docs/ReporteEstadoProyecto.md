# Riesgo Robos en León — Reporte de estado y contexto

Corte: 3 de noviembre de 2026 · rama `feat/sc-010-cierre` (SC-010, candidato a v1.0) · Fase 1 académica.

Sirve para que una persona o una conversación nueva entienda el proyecto sin leer todo el repo. Hecho a partir de `docs/planProyecto.docx` (v1.1), `CLAUDE.md`, la documentación A3/A4/A5 y el código. Lo que dice de pruebas se ejecutó el 2026-11-03 contra el stack real con Docker (ver sección 4).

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

**Tablas (modelos SQLAlchemy y migraciones `0001`–`0010`):** `rol`, `usuario`, `bitacora_auditoria`, `colonia`, `colonia_alias`, `tipo_robo`, `lote_carga`, `robo_reportado`, `historial_robo`, `version_modelo`, `prediccion_riesgo`, `corrida_pipeline`, `activacion_modelo`. Vistas `v_accidentes_activos`, `v_ranking_activo` y `v_colonia_vecindad`.

**Convenciones:** tablas y campos en español (`robo_reportado`, `id_colonia`, `fecha_hecho`); en UI/API se dice «accidentes». Type hints en todo Python. Cambios de esquema solo por migraciones Alembic. Todo corre en contenedores; nada se instala en el host.

## 4. Estado actual (v1.0 candidata)

**Implementado y verificado:**
- **Infra:** Docker Compose con `web` (nginx), `api` (healthcheck) y `db` (PostgreSQL 16); perfiles `test` (`api_test` :8001, `web_test` :8081) y `batch` (`pipeline`).
- **Datos:** migraciones `0001`–`0010` (esquema, roles `claude_lector` y `pipeline_ml`, `requiere_verificacion`, versiones de modelo y predicciones, `v_ranking_activo`, `corrida_pipeline`, `v_colonia_vecindad`, `activacion_modelo`, `prediccion_riesgo.pasos`). ETL de la Fiscalía cargado: ~56 mil registros (ene 2020–ago 2026), sin calle, colonias normalizadas con alias.
- **API `/api/v1`:** autenticación JWT con roles (MANDO, ANALISTA, ADMIN_DATOS), límite de intentos de login, bitácora de auditoría, colonias, tipos de robo, accidentes (CRUD con borrado lógico, motivo, restaurar e historial), importación CSV con reporte fila por fila, lotes, riesgo (`ranking`, `mapa`, `resumen`, `colonias/{id}`), series de incidencia y modelos (`activo`, listado, activar con motivo).
- **Front real:** `login.html`, `index.html` (dashboard general y de colonia, mapa Leaflet con círculos, calendario semanal, insignia de modelo, comparación de modelos para ANALISTA/ADMIN_DATOS) y `accidentes.html` (CRUD con permisos por rol). Tailwind, fuentes y Leaflet sirven desde `web/vendor/`; solo las teselas de OpenStreetMap se piden fuera.
- **Pipeline ML por lotes (`pipeline/`):** panel colonia-periodo (día y semana ISO), baselines, rejilla de candidatos por grupo de horizonte, evaluación temporal, registro de corridas y predicciones versionadas. **Modelos activos: baseline (media móvil)**, porque ningún candidato cumplió la regla D21.
- **Pruebas (2026-11-03):** `pytest` pipeline 337, `pytest` API 14 (`api/app/tests`, base `_test`), `scripts/prueba_riesgo.sh` 385, `scripts/prueba_front.sh` 55, `scripts/prueba_api.sh` (roles y CRUD) y `scripts/ci.sh`, que encadena todo en un stack aislado; CI en `.github/workflows/ci.yml`.

**Solicitudes de cambio:** SC-001…SC-010 en `docs/solicitudes_cambio.md`; riesgos y pendientes en `docs/pendientes.md`.

## 5. Límites conocidos de v1.0
- Un modelo mejor que el baseline: no existe (D21).
- No se corrió `modelos` en los grupos de día ni `predecir` por grupo contra la base real, ni hay datos de septiembre cargados (SC-008).
- Sin pantalla de activar modelo, selector de horizonte ni importar CSV (existen solo en la API).
- Sin cartografía validada: mapa de puntos, no coroplético.
- `PUT /accidentes/{id}` (solo `PATCH`); macrozonas, desglose por tipo y exportación de registros no existen en la API.
- Token en `sessionStorage` (sin cookie `HttpOnly`); las teselas de OpenStreetMap revelan la zona consultada (se apagan con `TESELAS_URL = ""`).
- El plan dice React + TypeScript; el stack fijo es front estático (se actualiza en el plan v1.2).

## 6. Documentos y reglas
- Fuente de verdad del alcance: `docs/planProyecto.docx`. Diagramas: `docs/diagramas.pdf` y `docs/Riesgo_Robos_Leon_Diagramas.drawio` (contexto, DAR, DER 0001–0010). Diccionario, objetos de BD y API: `Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md`.
- Guía para quien consulta el tablero: `docs/guia_interpretacion.md`. Reporte académico: `docs/reporte_academico.md`.
- Reglas de trabajo, comandos y estado detallado del repo: `CLAUDE.md`. Evidencia: `docs/pruebas.md`, `docs/pruebasPredictivo.md`, `docs/sc008_evidencia.md`, `docs/sc009_evidencia.md`, `docs/ml/`.
