# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Resumen del proyecto

«Riesgo Robos en León»: plataforma web que estima un índice de riesgo de robos reportados por colonia y periodo, con ranking, mapa y un módulo CRUD de accidentes. Es un proyecto académico (Fase 1). **El plan en `docs/planProyecto.docx` es la fuente de verdad del alcance**; si algo no está ahí, pregunta antes de construirlo.

## Stack fijo

- API: FastAPI + SQLAlchemy 2 + Pydantic 2 + Alembic (Python con type hints).
- Base de datos: PostgreSQL 16.
- Front: HTML/CSS/JS estático servido por nginx (sin framework ni build de Node).
- Orquestación: Docker Compose con los servicios `web` (nginx), `api` y `db`.

## Estructura de carpetas propuesta

```
api/         # FastAPI: app/ (routers, modelos, esquemas), alembic/, Dockerfile
web/         # front estático (HTML/CSS/JS) + nginx.conf + Dockerfile
docs/        # plan y diagramas (fuente de verdad)
prototipo/   # maquetas HTML de referencia visual; no se despliegan
docker-compose.yml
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
- Los datos de riesgo son simulados mientras no exista el modelo real; toda pantalla que los muestre lo indica de forma visible.
- El front nunca muestra calle ni datos personales, y todo texto que viene de la API se escapa antes de insertarlo en el HTML.

## Comandos frecuentes

Aún no existen `docker-compose.yml` ni `api/`; estos son los comandos objetivo.

```bash
docker compose up -d --build        # levantar web, api y db
docker compose down                 # detener (agrega -v para borrar el volumen de la BD)
docker compose logs -f api          # logs de un servicio (api, web o db)
docker compose exec api alembic revision --autogenerate -m "mensaje"   # nueva migración
docker compose exec api alembic upgrade head                          # aplicar migraciones
docker compose exec db psql -U <usuario> -d <base>                    # consola SQL
```

## MCP de base de datos

`.mcp.json` define el servidor `postgres` (DBHub en Docker: `docker run -i --rm bytebase/dbhub`, sin `npx`). Se conecta a `host.docker.internal:5433` con el rol `claude_lector` (migración `0002`).

- **El stack debe estar levantado** (`docker compose up -d`) para que el MCP funcione: usa el puerto 5433 publicado por `db` y el rol lo crea `alembic upgrade head` al arrancar `api`. Hace falta Docker Desktop (Windows/Mac) corriendo. Tras crear o editar `.mcp.json`, reinicia la sesión y aprueba el servidor.
- Rol de solo lectura: `SELECT` sobre las tablas y `v_accidentes_activos`, sin `hash_password`. Contraseña de desarrollo por defecto `claude_lector_dev`, sobrescribible con `CLAUDE_LECTOR_PASSWORD` (compose y `.mcp.json` la leen; Claude Code no lee `.env`, expórtala en la shell).
- Ojo: el rol también ve `robo_reportado` directo, o sea registros eliminados. Para conteos de vigentes consulta `v_accidentes_activos`.

## Estado del repo

Proyecto académico en español («Riesgo Robos en León»): plataforma de apoyo a la decisión que estima un índice de riesgo de robos reportados por colonia y periodo, más un módulo CRUD de «accidentes» (robos reportados). **Todavía no hay backend, ETL ni modelo implementados**; solo documentación, un esquema SQL y un prototipo estático. No hay build, lint ni tests.

- `docs/planProyecto.docx`: plan y propuesta técnica (alcance Fase 1, indicadores, módulo de IA, riesgos, ética). Fuente de verdad funcional. `docs/diagramas.pdf`: diagramas de contexto (A1), DAR (A2) y DER (A3); es un PDF sin capa de texto, léelo de forma visual.
- `Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md`: diccionario de datos, objetos de BD y diseño de la API REST (FastAPI, prefijo `/api/v1`, JWT).
- `schema_riesgo_robos.sql`: esquema PostgreSQL 16 ejecutable (tablas, CHECKs, 2 índices, 2 vistas). Referencia del modelo de datos; se prueba dentro del contenedor `db`, no con un `psql` del host.
- `prototipo/`: `mapaPrincipal.html` (mapa/ranking/detalle de colonia) y `registrosRobos.html` (Consultar/Crear/Editar/Eliminar). HTML autocontenido con Tailwind por CDN y Google Fonts; se abre directo en el navegador. Los datos son estáticos de ejemplo, sin llamadas a API.

## Arquitectura (objetivo, definida en los docs)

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

- `registrosRobos.html` presenta «Eliminar definitivamente / acción destructiva permanente» y no tiene CSV, historial, roles ni restauración; el plan exige borrado lógico con motivo. Al alinear el prototipo, sigue el plan.
- `Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md` referencia `Riesgo_Robos_Leon_Diagramas.drawio`, que no está en el repo.
- En UI/API se dice «accidentes»; en BD el término es `robo_reportado`.
