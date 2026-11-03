# Riesgo Robos en León

Plataforma web de apoyo a la decisión (proyecto académico, Fase 1) que estima un **índice de riesgo de robos reportados** por colonia y periodo (día o semana), con ranking, mapa y un módulo CRUD de «accidentes» (robos reportados).

> El índice (0–100) es una **prioridad relativa**, no una probabilidad. Los datos son denuncias a la Fiscalía: hay subregistro. Se usa solo de forma agregada por colonia; nunca se muestran calles ni datos personales.

El riesgo que muestra el panel viene del **modelo activo** (tablas `version_modelo` y `prediccion_riesgo`, escritas por el pipeline), no de datos simulados. Cada pantalla indica qué modelo lo estima y avisa si no hay modelo activo o si los datos cambiaron después de entrenar. Hoy los modelos activos son la media móvil (baseline) porque ningún candidato superó la regla D21.

Fuente de verdad del alcance: `docs/planProyecto.docx`. Guía para trabajar en el repo: [CLAUDE.md](CLAUDE.md).

## Requisitos

Solo Docker Desktop (Compose v2). No se instala nada más en la máquina: todo corre en contenedores.

## Puesta en marcha

1. Crea `.env` a partir de `.env.example` (no se sube a git). Son obligatorias:
   - `POSTGRES_PASSWORD`
   - `JWT_SECRET` (mínimo 32 caracteres; p. ej. `openssl rand -hex 32`)
   - `PIPELINE_ML_PASSWORD` (8–64 caracteres; p. ej. `openssl rand -hex 16`)
2. Levanta el stack:

   ```bash
   docker compose up -d --build
   ```

   Front en <http://localhost:8080>, API directa en `:8000` (`/api/health`), base en `:5433`.
3. Carga datos de ejemplo y los usuarios de desarrollo: `docker compose exec api python -m app.seed` (`mando@ejemplo.mx`, `analista@ejemplo.mx` y `admin@ejemplo.mx`; contraseña `SEED_PASSWORD`, o el valor por defecto de `api/app/seed.py`).

## Datos reales (ETL)

Los CSV de la Fiscalía **no viajan en git**: `datos/` está en `.gitignore`. Copia ahí, antes de correr el ETL:

| Archivo | Contenido |
|---|---|
| `datos/colonias.csv` | catálogo de colonias (nombre, municipio, lat, lon); obligatorio |
| `datos/20XX.csv` (`2020.csv`, `2021.csv`…) | robos por año (delito, municipio, anio, mes_nombre, dia, colonia, calle, forma_accion); al menos uno |
| `datos/alias.csv` | equivalencias de nombre de colonia; opcional |

Después:

```bash
docker compose exec api python -m app.etl.cargar
```

El ETL es repetible, no guarda la calle y escribe `datos/reporte_sin_match.csv` con los nombres de colonia que no resolvió. Compose monta `./datos` en `/app/datos` del contenedor `api`.

## Pipeline de ML (por lotes)

El ML corre en el servicio `pipeline` (perfil `batch`: no arranca con `docker compose up`). Lee solo de `v_accidentes_activos` y escribe solo en `version_modelo` y `prediccion_riesgo`, con el rol `pipeline_ml`. Cada comando recibe `--granularidad dia|semana` donde aplica. Los reportes se escriben en `docs/ml/` y los modelos en `pipeline/artefactos/` (ignorado por git).

```bash
# 1. Panel colonia-periodo (imprime el reporte y el hash del dataset)
docker compose run --rm pipeline python -m pipeline.panel --granularidad dia
# 2. Baselines en validación -> docs/ml/reporte_baseline.md
docker compose run --rm pipeline python -m pipeline.reporte
# 3. Candidatos (Poisson, HGB, logística) en validación -> docs/ml/reporte_modelos.md y artefactos/oficial_<granularidad>.json
docker compose run --rm pipeline python -m pipeline.modelos
# 4. Reentrena el oficial, mide la prueba (2026) una vez, registra la versión INACTIVA y sus predicciones -> docs/ml/reporte_final.md
docker compose run --rm pipeline python -m pipeline.predecir
# 5. Activa una versión (solo desplaza a la activa de su mismo horizonte)
docker compose run --rm pipeline python -m pipeline.activar --version <id_version_modelo>
```

Opcionales: `pipeline.diagnostico` (dispersión de la etiqueta) y `pipeline.evaluar --granularidad dia` (métricas de baselines sin escribir). `predecir` necesita `artefactos/oficial_<granularidad>.json`, que crea el paso 3. Activar no tiene autenticación ni bitácora hoy (SC-004).

Reglas del pipeline: nunca usa datos posteriores a la fecha que predice; toda corrida fija la semilla (42) y guarda el hash del dataset; entrenamiento 2020–2024, validación 2025, prueba 2026-01-01 a 2026-08-31; si ningún candidato supera de forma estable al baseline, el baseline sigue como oficial. Decisiones y motivos en [docs/ml/decisiones.md](docs/ml/decisiones.md).

## Pruebas

```bash
docker compose run --rm pipeline python -m pytest   # pipeline: datos sintéticos
scripts/prueba_api.sh                               # API vía nginx: CRUD, autenticación y roles (requiere el stack arriba)
scripts/prueba_riesgo.sh                            # endpoints de riesgo con predicciones sintéticas, en una base de prueba (perfil test)
```

Los datos de las pruebas del pipeline son sintéticos, no los CSV reales. Estado conocido: `tests/test_activar.py` (y la parte de versiones de `test_predecir.py`) se conecta a la base del stack con rollback y falla mientras haya versiones activas; ver «Pendiente».

## Estructura

```
api/         FastAPI + SQLAlchemy + Alembic: app/ (routers, models, schemas, seed, etl/), alembic/
web/         front estático (login.html, index.html, accidentes.html, js/) servido por nginx
pipeline/    ML por lotes: pipeline/ (paquete), tests/, artefactos/ (ignorado)
docs/        plan, diagramas, pendientes.md, pruebas.md, pruebasPredictivo.md, solicitudes_cambio.md, reglas_negocio.md; docs/ml/ reportes y decisiones del modelo
prototipo/   maquetas HTML de referencia visual (no se despliegan)
scripts/     prueba_api.sh, prueba_riesgo.sh, datos_prueba_riesgo.sql
datos/       CSV de la Fiscalía (ignorado por git)
docker-compose.yml  servicios web, api, db; perfiles batch (pipeline) y test (api_test, web_test)
```

## Pendiente

Detalle y pasos para reproducir en [docs/pendientes.md](docs/pendientes.md) y [docs/solicitudes_cambio.md](docs/solicitudes_cambio.md).

- Un modelo que supere al baseline (hoy los activos son la media móvil).
- Endurecer la autenticación: límite de intentos de login, bitácora de auditoría, revocación de tokens, cambio de contraseña, y control de quién activa un modelo (R12–R14, SC-004).
- Pipeline: unificar el hash del dataset entre módulos, limitar la medición de la prueba a una vez por granularidad, fijar el universo de colonias con datos de entrenamiento, registrar semilla y hash en todos los reportes y mover las pruebas que usan la base real a una base de prueba.
- Importación CSV desde la interfaz, `PUT` de accidentes, cartografía validada, pruebas automatizadas del front y lint.
- Servir Tailwind y las fuentes localmente (hoy vienen de CDN).
