# Riesgo Robos en León — Documentación de apoyo A3, A4 y A5 (v2, con módulo CRUD)

Complementa `docs/Riesgo_Robos_Leon_Diagramas.drawio` (recreado en SC-010 con las migraciones `0001`–`0010`) (A1 contexto, A2 DAR, A3 DER). Esta versión incorpora la página **«Listado de accidentes»**: consultar, registrar (encuesta o CSV), modificar y eliminar. En la interfaz y la API se usa «accidentes»; en la base de datos se conserva `robo_reportado`, el término del plan.

## A3 · Diccionario de datos (DDA)

Convenciones: **PK** llave primaria · **FK→tabla** llave foránea · **UQ** valor único · «Obl.» = obligatorio (NOT NULL). Los estados usan restricciones `CHECK` con valores acotados.

### Seguridad y auditoría

**`rol`** — Perfiles de acceso al sistema.

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_rol` | SMALLINT | PK | Sí | Identificador del rol | Autogenerado |
| `nombre` | VARCHAR(30) | UQ | Sí | Nombre del rol | ANALISTA, MANDO, ADMIN_DATOS |
| `descripcion` | VARCHAR(200) |  | No | Qué puede hacer el rol | Texto libre |

**`usuario`** — Personas que entran al dashboard.

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_usuario` | INTEGER | PK | Sí | Identificador del usuario | Autogenerado |
| `id_rol` | SMALLINT | FK→rol | Sí | Rol asignado | FK a rol |
| `correo` | VARCHAR(254) | UQ | Sí | Correo institucional (login) | Único |
| `nombre_completo` | VARCHAR(120) |  | Sí | Nombre de la persona | - |
| `hash_password` | VARCHAR(255) |  | Sí | Contraseña cifrada (argon2/bcrypt) | Nunca en texto plano |
| `activo` | BOOLEAN |  | Sí | Cuenta habilitada | Default TRUE |
| `creado_en` | TIMESTAMPTZ |  | Sí | Fecha de alta | Default now() |

**`bitacora_auditoria`** — Registro de quién hizo qué y cuándo en la API (auditoría de accesos).

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_bitacora` | BIGINT | PK | Sí | Identificador del evento | Autogenerado |
| `id_usuario` | INTEGER | FK→usuario | No | Quién hizo la acción | FK a usuario; NULL en login fallido |
| `accion` | VARCHAR(60) |  | Sí | Acción realizada (LOGIN, CONSULTA_RANKING, CARGA_ARCHIVO...) | - |
| `endpoint` | VARCHAR(200) |  | Sí | Ruta invocada | - |
| `metodo_http` | VARCHAR(7) |  | Sí | Verbo HTTP | GET, POST, PUT, PATCH, DELETE |
| `codigo_respuesta` | SMALLINT |  | Sí | Código HTTP devuelto | 100 a 599 |
| `ip_origen` | INET |  | No | IP de origen | - |
| `ocurrido_en` | TIMESTAMPTZ |  | Sí | Momento del evento | Default now() |

**`historial_robo`** — Historial de cambios de cada accidente: quién lo creó, modificó, eliminó o restauró, con valores antes y después.

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_historial` | BIGINT | PK | Sí | Identificador del cambio | Autogenerado |
| `id_robo` | BIGINT | FK→robo_reportado | Sí | Registro afectado | FK a robo_reportado |
| `id_usuario` | INTEGER | FK→usuario | Sí | Quién hizo el cambio | FK a usuario |
| `accion` | VARCHAR(10) |  | Sí | Operación realizada | CREAR, MODIFICAR, ELIMINAR, RESTAURAR |
| `valores_anteriores` | JSONB |  | No | Campos antes del cambio | NULL al crear |
| `valores_nuevos` | JSONB |  | No | Campos después del cambio | NULL al eliminar |
| `motivo` | VARCHAR(200) |  | No | Justificación del cambio | Obligatorio al ELIMINAR |
| `ocurrido_en` | TIMESTAMPTZ |  | Sí | Momento del cambio | Default now() |

### Territorio y catálogos

**`colonia`** — Catálogo de colonias con latitud y longitud del centroide (un punto por colonia en el mapa); listo para recibir cartografía validada.

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_colonia` | INTEGER | PK | Sí | Identificador de la colonia | Autogenerado |
| `nombre_oficial` | VARCHAR(150) |  | Sí | Nombre para mostrar | - |
| `nombre_normalizado` | VARCHAR(150) | UQ | Sí | Nombre sin acentos, mayúsculas ni signos | Único |
| `latitud` | DOUBLE PRECISION |  | No | Latitud del centroide (punto en el mapa) | NULL si no hay coordenada; 20.80–21.40; va con longitud |
| `longitud` | DOUBLE PRECISION |  | No | Longitud del centroide (punto en el mapa) | NULL si no hay coordenada; -102.00 a -101.35; va con latitud |
| `clave_cartografica` | VARCHAR(30) | UQ | No | Clave del polígono (INEGI/IMPLAN) | NULL mientras no haya cartografía validada |
| `cartografia_validada` | BOOLEAN |  | Sí | Habilita el mapa para esta colonia | Default FALSE |
| `activa` | BOOLEAN |  | Sí | Colonia vigente en el catálogo | Default TRUE |

**`colonia_alias`** — Catálogo de equivalencias de nombres (mitiga nombres de colonia ambiguos).

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_alias` | INTEGER | PK | Sí | Identificador del alias | Autogenerado |
| `id_colonia` | INTEGER | FK→colonia | Sí | Colonia a la que equivale | FK a colonia; ON DELETE CASCADE |
| `alias_normalizado` | VARCHAR(150) | UQ | Sí | Variante de escritura del nombre | Único: un alias apunta a una sola colonia |
| `origen` | VARCHAR(10) |  | Sí | Quién creó la equivalencia | FISCALIA, MANUAL |
| `creado_en` | TIMESTAMPTZ |  | Sí | Fecha de alta | Default now() |

**`tipo_robo`** — Catálogo normalizado de tipos de robo.

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_tipo_robo` | SMALLINT | PK | Sí | Identificador del tipo | Autogenerado |
| `clave` | VARCHAR(30) | UQ | Sí | Clave estable del tipo | Catálogo cerrado de 7: CASA_HABITACION, MOTOCICLETA, NEGOCIO, TRANSEUNTE, AUTOPARTES, VEHICULO, DIVERSOS |
| `nombre` | VARCHAR(80) |  | Sí | Nombre para mostrar | - |
| `activo` | BOOLEAN |  | Sí | Tipo vigente | Default TRUE |

### Carga y datos históricos

**`lote_carga`** — Cada archivo cargado (histórico de la Fiscalía o CSV desde la página), con su calidad.

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_lote` | INTEGER | PK | Sí | Identificador de la carga | Autogenerado |
| `id_usuario` | INTEGER | FK→usuario | Sí | Quién cargó el archivo | FK a usuario |
| `tipo_carga` | VARCHAR(8) |  | Sí | Tipo de carga | FISCALIA (histórico masivo), CSV (desde la página Listado de accidentes) |
| `nombre_archivo` | VARCHAR(255) |  | Sí | Nombre original del archivo | - |
| `hash_archivo` | CHAR(64) | UQ | Sí | SHA-256 del archivo | Único: evita cargar el mismo archivo dos veces |
| `version_dataset` | VARCHAR(30) |  | No | Versión del dataset resultante | Ej. v2026.08.1; NULL hasta que el ETL consolida |
| `fecha_corte` | DATE |  | No | Fecha del último registro de la fuente | NULL si la fuente no la indica |
| `registros_leidos` | INTEGER |  | Sí | Filas leídas del archivo | >= 0 |
| `registros_validos` | INTEGER |  | Sí | Filas aceptadas | >= 0 |
| `registros_excluidos` | INTEGER |  | Sí | Filas descartadas por calidad | >= 0; válidos + excluidos <= leídos |
| `estado` | VARCHAR(10) |  | Sí | Estado del procesamiento | RECIBIDO, PROCESANDO, PROCESADO, ERROR |
| `cargado_en` | TIMESTAMPTZ |  | Sí | Fecha y hora de carga | Default now() |

**`robo_reportado`** — Un accidente (robo reportado) depurado, venga de la Fiscalía, de un CSV o de la encuesta. Sin calle ni datos personales.

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_robo` | BIGINT | PK | Sí | Identificador del accidente (robo reportado) | Autogenerado |
| `id_lote` | INTEGER | FK→lote_carga | No | Carga de origen (trazabilidad) | FK a lote_carga; NULL solo si origen = ENCUESTA |
| `id_tipo_robo` | SMALLINT | FK→tipo_robo | Sí | Tipo de robo normalizado | FK a tipo_robo |
| `id_colonia` | INTEGER | FK→colonia | No | Colonia validada | FK a colonia; NULL si AMBIGUA o SIN_COLONIA |
| `fecha_hecho` | DATE |  | Sí | Fecha del robo reportado | Sin hora; la API rechaza fechas futuras |
| `fila_origen` | INTEGER |  | No | Número de fila en el archivo | > 0; NULL en encuesta; único junto con id_lote |
| `forma_accion` | VARCHAR(13) |  | No | Forma de acción (2 opciones) | CON_VIOLENCIA, SIN_VIOLENCIA; obligatoria salvo en histórico de la Fiscalía |
| `estado_colonia` | VARCHAR(11) |  | Sí | Resultado de la asignación de colonia | VALIDADA, AMBIGUA, SIN_COLONIA |
| `origen` | VARCHAR(8) |  | Sí | Cómo entró el registro | FISCALIA, CSV, ENCUESTA |
| `eliminado` | BOOLEAN |  | Sí | Borrado lógico | Default FALSE; TRUE = oculto pero conservado |
| `requiere_verificacion` | BOOLEAN |  | Sí | Marca informativa: la colonia o la fecha son dudosas (SC-001) | Default FALSE; la pone y quita el analista; no cambia el análisis ni el modelo |
| `creado_en` | TIMESTAMPTZ |  | Sí | Fecha de alta del registro | Default now() |
| `actualizado_en` | TIMESTAMPTZ |  | Sí | Última modificación | Default now(); la API lo actualiza en cada cambio |

### Modelo y predicciones

**`version_modelo`** — Cada modelo entrenado, con parámetros y métricas (trazabilidad).

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_version_modelo` | INTEGER | PK | Sí | Identificador de la versión | Autogenerado |
| `nombre_algoritmo` | VARCHAR(30) | UQ | Sí | Algoritmo | BASELINE_PROMEDIO, REGRESION_LOGISTICA, RANDOM_FOREST, POISSON_GLM, XGBOOST |
| `version` | VARCHAR(20) | UQ | Sí | Versión del modelo | Único junto con nombre_algoritmo |
| `version_dataset` | VARCHAR(30) |  | Sí | Dataset con que se entrenó | - |
| `variables_usadas` | JSONB |  | Sí | Lista de variables (calendario, rezagos...) | - |
| `hiperparametros` | JSONB |  | Sí | Hiperparámetros del entrenamiento | - |
| `umbral_percentil` | NUMERIC(4,1) |  | Sí | Percentil que define 'mayor riesgo' | 50 a 99; default 80 (top 20%) |
| `periodo_eval_inicio` | DATE |  | Sí | Inicio del periodo de prueba temporal | - |
| `periodo_eval_fin` | DATE |  | Sí | Fin del periodo de prueba temporal | >= inicio |
| `k_evaluacion` | SMALLINT |  | Sí | K usado en Recall@K y Precision@K | > 0 |
| `recall_at_k` | NUMERIC(5,4) |  | No | Recall@K | 0 a 1 |
| `precision_at_k` | NUMERIC(5,4) |  | No | Precision@K | 0 a 1 |
| `f1_score` | NUMERIC(5,4) |  | No | F1-score | 0 a 1 |
| `pr_auc` | NUMERIC(5,4) |  | No | PR-AUC | 0 a 1 |
| `supera_baseline` | BOOLEAN |  | No | Mejora estable frente al baseline | - |
| `es_activa` | BOOLEAN |  | Sí | Versión que usa el dashboard | Solo una TRUE a la vez (índice único parcial) |
| `entrenado_en` | TIMESTAMPTZ |  | Sí | Fecha de entrenamiento | Default now() |

**`prediccion_riesgo`** — Score y ranking por colonia, periodo y versión de modelo.

| Campo | Tipo | Llave | Obl. | Descripción | Regla / valores permitidos |
|---|---|---|---|---|---|
| `id_prediccion` | BIGINT | PK | Sí | Identificador de la predicción | Autogenerado |
| `id_version_modelo` | INTEGER | FK→version_modelo | Sí | Modelo que la generó | FK a version_modelo |
| `id_colonia` | INTEGER | FK→colonia | Sí | Colonia evaluada | FK a colonia |
| `fecha_objetivo` | DATE |  | Sí | Inicio del periodo predicho | - |
| `horizonte` | VARCHAR(6) |  | Sí | Duración del periodo | DIA, SEMANA, MES |
| `score_riesgo` | NUMERIC(5,2) |  | Sí | Índice relativo de riesgo | 0 a 100 (no es probabilidad) |
| `nivel_prioridad` | VARCHAR(10) |  | Sí | Etiqueta de prioridad | BAJO, MODERADO, ALTO, MUY_ALTO |
| `posicion_ranking` | INTEGER |  | Sí | Lugar en el ranking del periodo | >= 1 |
| `en_top_k` | BOOLEAN |  | Sí | Pertenece al grupo prioritario | - |
| `variables_influyentes` | JSONB |  | No | Explicabilidad (no causalidad) | NULL si el método no la permite |
| `generada_en` | TIMESTAMPTZ |  | Sí | Fecha de generación | Default now() |

**Restricciones a nivel tabla**

- `lote_carga`: `registros_validos + registros_excluidos <= registros_leidos`.
- `robo_reportado`: `UNIQUE (id_lote, fila_origen)`; `(estado_colonia = 'VALIDADA') = (id_colonia IS NOT NULL)` (tiene colonia si y solo si fue validada); `(origen = 'ENCUESTA') = (id_lote IS NULL)` (la encuesta no viene de un archivo; Fiscalía y CSV sí); `(id_lote IS NULL) = (fila_origen IS NULL)`; `forma_accion IN ('CON_VIOLENCIA','SIN_VIOLENCIA')`, obligatoria salvo en el histórico de la Fiscalía (`origen = 'FISCALIA' OR forma_accion IS NOT NULL`).
- `colonia`: `latitud` entre 20.80 y 21.40, `longitud` entre -102.00 y -101.35 (caja envolvente de León) y `(latitud IS NULL) = (longitud IS NULL)`: ambas o ninguna.
- `historial_robo`: `accion <> 'ELIMINAR' OR motivo IS NOT NULL` — no se puede eliminar sin justificar.
- `prediccion_riesgo`: `UNIQUE (id_version_modelo, id_colonia, fecha_objetivo, horizonte)` — no hay predicciones duplicadas.
- `version_modelo`: `UNIQUE (nombre_algoritmo, version)`, `periodo_eval_fin >= periodo_eval_inicio` e índice único parcial `ux_version_modelo_activa` (solo una versión activa).

**Relaciones (1 padre → N hijos)**

- `rol` → `usuario` por `id_rol` (obligatoria).
- `usuario` → `bitacora_auditoria` por `id_usuario` (opcional).
- `colonia` → `colonia_alias` por `id_colonia` (obligatoria).
- `usuario` → `lote_carga` por `id_usuario` (obligatoria).
- `lote_carga` → `robo_reportado` por `id_lote` (obligatoria).
- `tipo_robo` → `robo_reportado` por `id_tipo_robo` (obligatoria).
- `colonia` → `robo_reportado` por `id_colonia` (opcional).
- `robo_reportado` → `historial_robo` por `id_robo` (obligatoria).
- `usuario` → `historial_robo` por `id_usuario` (obligatoria).
- `version_modelo` → `prediccion_riesgo` por `id_version_modelo` (obligatoria).
- `colonia` → `prediccion_riesgo` por `id_colonia` (obligatoria).

**Qué cambió respecto a la versión anterior.** `robo_reportado` gana `origen`, `eliminado` (borrado lógico), `creado_en` y `actualizado_en`, y `id_lote` / `fila_origen` pasan a ser opcionales (la encuesta no viene de un archivo). `lote_carga` gana `tipo_carga` y sus campos de dataset pasan a opcionales. Se agrega la tabla `historial_robo`.

## A4 · Objetos de base de datos (PostgreSQL)

La rúbrica pide un índice y una vista; se entregan dos de cada uno porque el sistema ahora tiene dos consultas críticas: el ranking del dashboard y el listado de accidentes. Cada uno lleva su justificación.

### Índice 1 — listado de accidentes (nuevo)

```sql
CREATE INDEX ix_robo_listado
    ON robo_reportado (fecha_hecho DESC, id_robo DESC)
    WHERE NOT eliminado;
```

**Justificación.** La página «Listado de accidentes» muestra primero los más recientes y solo los vigentes, con paginación. Este índice entrega las filas ya ordenadas, así que PostgreSQL lee solo la página pedida y no ordena decenas de miles de registros. Es **parcial** (`WHERE NOT eliminado`): no indexa los borrados lógicos, por lo que es más pequeño y rápido. Se probó con 30,000 registros: el plan del listado usa `Index Scan using ix_robo_listado` sin forzarlo.

### Índice 2 — ranking Top-K

```sql
CREATE INDEX ix_prediccion_ranking
    ON prediccion_riesgo (id_version_modelo, horizonte, fecha_objetivo, score_riesgo DESC);
```

**Justificación.** La consulta principal del dashboard es «las K colonias con mayor score para este periodo y modelo»: filtra por versión, horizonte y fecha, y ordena por score. La restricción `UNIQUE` existente empieza por `(id_version_modelo, id_colonia, …)` y no sirve para ese orden. Este índice sigue el orden de la consulta y evita ordenar todas las filas. Cuesta algo de espacio y tiempo de escritura, pero las predicciones se escriben por lotes y se leen muchas veces.

### Vista 1 — accidentes vigentes (nueva)

```sql
CREATE VIEW v_accidentes_activos AS
SELECT  r.id_robo, r.fecha_hecho,
        r.id_tipo_robo, t.nombre AS tipo_robo,
        r.id_colonia,  c.nombre_oficial AS colonia,
        r.forma_accion, r.estado_colonia, r.origen, r.creado_en, r.actualizado_en,
        r.requiere_verificacion
FROM    robo_reportado r
JOIN    tipo_robo      t ON t.id_tipo_robo = r.id_tipo_robo
LEFT JOIN colonia      c ON c.id_colonia   = r.id_colonia
WHERE   NOT r.eliminado;
```

**Justificación.** Con borrado lógico, el error más peligroso es olvidar `WHERE NOT eliminado` y mostrar o modelar registros ya eliminados. La vista lo hace imposible: la API del listado, el ETL y el panel colonia-fecha leen de aquí. Además resuelve los nombres de catálogo (`LEFT JOIN` a colonia, porque algunos registros aún no tienen colonia validada) y no expone columnas internas (`id_lote`, `fila_origen`, `eliminado`).

### Vista 2 — ranking del modelo activo

```sql
CREATE VIEW v_ranking_activo AS
SELECT  p.id_colonia, c.nombre_oficial AS colonia, c.latitud, c.longitud,
        p.fecha_objetivo, p.horizonte, p.score_riesgo, p.nivel_prioridad, p.posicion_ranking, p.en_top_k,
        p.variables_influyentes,
        m.nombre_algoritmo AS modelo, m.version AS version_modelo, m.version_dataset
FROM    prediccion_riesgo p
JOIN    version_modelo    m ON m.id_version_modelo = p.id_version_modelo AND m.es_activa AND m.granularidad = p.horizonte
JOIN    colonia           c ON c.id_colonia        = p.id_colonia;
```

**Cambios respecto del diseño original (SC-005, migración `0006`).** La vista incluye `id_colonia` y las coordenadas (el mapa las necesita) y no expone hiperparámetros ni el puntaje bruto (`prediccion_riesgo.puntaje`). Hay **una versión activa por horizonte** (`DIA` y `SEMANA`): el índice único de `version_modelo` pasó a `(granularidad) WHERE es_activa`, y una versión activa debe tener granularidad. La vista solo trae las predicciones de cada versión activa en su propio horizonte.

**Justificación.** Simplifica (la API consulta una sola tabla virtual), garantiza que el dashboard solo vea el modelo activo, no expone hiperparámetros ni identificadores internos (el rol de BD de la API puede tener `SELECT` solo sobre las vistas) y mantiene la trazabilidad: cada fila muestra modelo, versión y versión del dataset.

El script completo está en `schema_riesgo_robos.sql`. Se ejecutó en PostgreSQL 16 con datos de ejemplo y se confirmó que se rechazan: encuesta con archivo, CSV sin archivo, eliminar sin motivo, acción inválida, score fuera de rango, fila duplicada y dos modelos activos.

## A5 · Diseño de la API (REST, FastAPI)

Prefijo común: `/api/v1`. Formato JSON. Autenticación: `Authorization: Bearer <JWT>`. Roles: **ANALISTA**, **MANDO** y **ADMIN_DATOS** («Todos» = los tres).

### Autenticación y catálogos

| # | Verbo | Ruta | Qué hace | Rol | Códigos de respuesta |
|---|---|---|---|---|---|
| 1 | **POST** | `/auth/login` | Recibe correo y contraseña, devuelve JWT (expira en 30 min) | Público | 200, 401, 422, 429 |
| 2 | **GET** | `/auth/me` | Datos y rol del usuario autenticado | Todos | 200, 401 |
| 3 | **GET** | `/colonias` | Lista colonias (`?activa=true&q=texto`) con `latitud` y `longitud`; alimenta el selector del formulario y los puntos del mapa | Todos | 200, 401, 422 |
| 4 | **GET** | `/colonias/{id_colonia}` | Detalle de una colonia | Todos | 200, 401, 404 |
| 5 | **GET** | `/tipos-robo` | Catálogo de tipos de robo; alimenta el selector del formulario | Todos | 200, 401 |

### Accidentes — página «Listado de accidentes» (CRUD)

| # | Verbo | Ruta | Qué hace | Rol | Códigos de respuesta |
|---|---|---|---|---|---|
| 6 | **GET** | `/accidentes` | **Consultar.** Lista paginada y filtrable (`?desde&hasta&id_colonia&id_tipo_robo&origen&estado_colonia&requiere_verificacion&orden&page&page_size`). `incluir_eliminados=true` solo para ADMIN_DATOS | Todos | 200, 401, 403, 422 |
| 7 | **GET** | `/accidentes/{id_robo}` | Detalle de un accidente | Todos | 200, 401, 404 |
| 8 | **POST** | `/accidentes` | **Crear desde encuesta (formulario).** Origen = ENCUESTA | ANALISTA, ADMIN_DATOS | 201, 401, 403, 422 |
| 9 | **POST** | `/accidentes/importaciones` | **Crear desde CSV** (multipart). Valida fila por fila y devuelve reporte (insertados, rechazados, errores). Origen = CSV | ANALISTA, ADMIN_DATOS | 201, 401, 403, 409, 413, 415, 422 |
| 10 | **PUT** | `/accidentes/{id_robo}` | **Modificar** reemplazando todos los campos editables | ANALISTA, ADMIN_DATOS | 200, 401, 403, 404, 409, 422 |
| 11 | **PATCH** | `/accidentes/{id_robo}` | **Modificar** solo algunos campos (p. ej. asignar colonia a un registro sin colonia) | ANALISTA, ADMIN_DATOS | 200, 401, 403, 404, 409, 422 |
| 12 | **DELETE** | `/accidentes/{id_robo}?motivo=...` | **Eliminar** (borrado lógico). El motivo es obligatorio | ADMIN_DATOS | 204, 401, 403, 404, 409, 422 |
| 13 | **POST** | `/accidentes/{id_robo}/restaurar` | Revierte un borrado lógico | ADMIN_DATOS | 200, 401, 403, 404, 409 |
| 14 | **GET** | `/accidentes/{id_robo}/historial` | Historial de cambios del registro (quién, qué y cuándo) | ANALISTA, ADMIN_DATOS | 200, 401, 403, 404 |

### Riesgo y modelo

| # | Verbo | Ruta | Qué hace | Rol | Códigos de respuesta |
|---|---|---|---|---|---|
| 15 | **GET** | `/riesgo/ranking` | Ranking Top-K del modelo activo (`?granularidad=dia&fecha_objetivo=2026-11-02&top_k=20`). `granularidad` es `dia` (por defecto) o `semana`; en semana la fecha es el lunes. Sin fecha, la más reciente con predicciones | Todos | 200, 401, 404, 422 |
| 16 | **GET** | `/riesgo/mapa` | Un punto por colonia para el mapa: `id_colonia`, nombre, `latitud`, `longitud`, score y nivel de riesgo del modelo activo (`?granularidad&fecha_objetivo`). Omite colonias sin coordenadas | Todos | 200, 401, 404, 422 |
| 17 | **GET** | `/riesgo/colonias/{id_colonia}` | Score, nivel, posición, tendencia (`SUBE`, `BAJA` o `IGUAL` y el cambio del índice contra la predicción anterior) y variables influyentes de una colonia (`?granularidad&fecha_objetivo`) | Todos | 200, 401, 404, 422 |
| 18 | **GET** | `/incidencia/series` | Conteo histórico de accidentes vigentes, agregado por periodo y nunca por registro (`?id_colonia&tipo_robo&desde&hasta&granularidad=mes`; `granularidad` es `dia`, `semana` o `mes`, por defecto `mes`). Los periodos sin accidentes salen con 0; sin colonia es el total de la ciudad | Todos | 200, 401, 404, 422 |
| 19 | **GET** | `/modelos/activo` | Los modelos activos (día y/o semana), cada uno con versión, fecha de entrenamiento, fecha de corte, rango de fechas con predicciones, métricas (sin hiperparámetros), advertencias y su propia bandera `datos_modificados_desde_entrenamiento` | Todos | 200, 401, 404 |

### Administración

| # | Verbo | Ruta | Qué hace | Rol | Códigos de respuesta |
|---|---|---|---|---|---|
| 20 | **POST** | `/admin/cargas` | Carga histórica masiva de la Fiscalía (CSV grande); la procesa el ETL | ADMIN_DATOS | 202, 401, 403, 409, 413, 415, 422 |
| 21 | **GET** | `/admin/cargas/{id_lote}` | Estado y reporte de calidad de una carga | ADMIN_DATOS | 200, 401, 403, 404 |
| 22 | **POST** | `/admin/colonias/{id_colonia}/alias` | Agrega una equivalencia de nombre de colonia | ADMIN_DATOS | 201, 401, 403, 404, 409, 422 |
| 23 | **DELETE** | `/admin/alias/{id_alias}` | Elimina una equivalencia | ADMIN_DATOS | 204, 401, 403, 404 |
| 24 | **PATCH** | `/admin/modelos/{id_version_modelo}` | Activa una versión de modelo (`{"es_activa": true}`) | ADMIN_DATOS | 200, 401, 403, 404, 409, 422 |

Total: 24 endpoints. Códigos: 200 OK · 201 Created · 202 Accepted (procesamiento asíncrono) · 204 No Content · 401 sin autenticar · 403 sin permiso · 404 no existe (o no hay predicción para ese periodo) · 409 conflicto (archivo ya cargado, registro eliminado que se intenta editar, eliminar algo ya eliminado, restaurar algo vigente, alias duplicado) · 413 archivo muy grande · 415 tipo no soportado · 422 datos inválidos (FastAPI; la presentación usa 400 para el mismo caso) · 429 demasiadas peticiones.

### Permisos por operación

| Operación | MANDO | ANALISTA | ADMIN_DATOS |
|---|---|---|---|
| Consultar accidentes, ranking y mapa | Sí | Sí | Sí |
| Crear (encuesta o CSV) | No | Sí | Sí |
| Modificar | No | Sí | Sí |
| Ver historial de cambios | No | Sí | Sí |
| Eliminar y restaurar | No | No | Sí |
| Ver registros eliminados | No | No | Sí |
| Carga histórica, alias de colonias y activar modelo | No | No | Sí |

### Reglas de negocio del CRUD

- **Campos editables:** `fecha_hecho`, `id_tipo_robo`, `id_colonia`, `forma_accion`. No se pueden cambiar `origen`, `id_lote`, `fila_origen` ni `creado_en`.
- **Encuesta:** captura exactamente los campos de la Fiscalía (fecha, tipo de robo, colonia y forma de acción), sin calle ni datos personales. Tipo de robo, colonia y forma de acción (Con violencia / Sin violencia) son listas cerradas, no texto libre. La colonia se elige del catálogo, por lo que el registro nace `VALIDADA`.
- **CSV:** columnas requeridas validadas; la colonia se busca por nombre normalizado y alias. Si no coincide, el registro entra como `SIN_COLONIA` o `AMBIGUA` y queda visible en el listado para corregirlo con `PATCH`; al asignar colonia pasa a `VALIDADA`. Máximo 5 MB y 5,000 filas; más que eso va por `/admin/cargas`.
- **Cada escritura es una transacción:** actualiza `robo_reportado`, inserta en `historial_robo` (valores antes y después) y en `bitacora_auditoria`.
- **Eliminar es lógico:** `eliminado = TRUE` y se conserva el registro. Los registros eliminados no entran al listado normal, al panel ni al entrenamiento.
- **Efecto en el modelo:** si hay altas, modificaciones, eliminaciones o restauraciones (`historial_robo`) o cargas de lote (`lote_carga`) posteriores a `entrenado_en` de un modelo activo, `/modelos/activo` devuelve `datos_modificados_desde_entrenamiento = true` para ese modelo y el dashboard muestra un aviso; el reentrenamiento sigue siendo una decisión del responsable de datos.
- **Sin modelo o sin predicciones (SC-005):** sin modelo activo, `/riesgo/*` y `/modelos/activo` responden 404 («No hay un modelo activo…»); una fecha sin predicciones responde 404 con el rango disponible y no se sustituye por otra. Si solo hay un modelo activo, `/modelos/activo` trae ese y las llamadas de riesgo a la otra granularidad dan 404.

### Medidas de seguridad

| Medida | Cómo se aplica |
|---|---|
| **JWT con roles** | Se emite en `/auth/login`; lleva `sub`, `rol` y `exp` (30 min). Cada endpoint declara qué roles acepta (ver tabla de permisos); sin token → 401, rol insuficiente → 403. Contraseñas con argon2/bcrypt; la clave de firma vive en una variable de entorno. |
| **Validación de entradas** | Modelos Pydantic: `fecha_hecho` ISO, no futura y desde 2020-01-01; `id_tipo_robo` e `id_colonia` deben existir y estar activos; `forma_accion` ∈ {CON_VIOLENCIA, SIN_VIOLENCIA}; `id_tipo_robo` solo de los 7 tipos del catálogo; `latitud`/`longitud` (solo carga de catálogo por ADMIN_DATOS) dentro de la caja de León; `horizonte` ∈ {DIA, SEMANA, MES}; `top_k` 1–100; `page_size` máximo 100; `motivo` de eliminación 5–200 caracteres. Archivos: solo `.csv` (`text/csv`), máximo 5 MB en importaciones y 20 MB en cargas. Consultas parametrizadas contra inyección SQL. |
| **CORS** | Solo el origen del dashboard (p. ej. `https://riesgo-robos.ejemplo.mx`), métodos GET, POST, PUT, PATCH, DELETE y OPTIONS, encabezados `Authorization` y `Content-Type`. Nunca `*`. Sin cookies. |
| **HTTPS / TLS** | Obligatorio de extremo a extremo hasta Nginx; HSTS activado. |
| **Límite de peticiones** | `/auth/login`: 5 por minuto por IP (429); escrituras (`POST`, `PUT`, `PATCH`, `DELETE`): 30 por minuto por usuario; resto: 60 por minuto. |
| **No exponer de más** | Las respuestas no incluyen calle, `hash_password` ni columnas internas; la encuesta y los CSV rechazan campos no permitidos; errores genéricos sin trazas. |
| **Auditoría** | Cada alta, edición y baja queda en `historial_robo` y cada petición relevante en `bitacora_auditoria`. |

## Justificación de decisiones de arquitectura

**1. El modelo de ML corre por lotes, no dentro de la API.** El plan trabaja con datos históricos y unidad colonia-fecha, así que no hay razón para recalcular en cada clic. El módulo de ML entrena, valida temporalmente y guarda predicciones versionadas en `prediccion_riesgo`; la API solo lee. Ganamos respuestas rápidas, una API ligera y fácil de asegurar, y trazabilidad exacta de qué modelo y dataset produjo cada score. El costo es que los scores no se actualizan hasta el siguiente lote, aceptable para planeación preventiva.

**2. Arquitectura en capas con red privada y DMZ.** Front end → Nginx (DMZ) → API → PostgreSQL, como el ejemplo de 3 capas de la presentación. Cada capa solo habla con la contigua y solo Nginx es visible desde internet; la base de datos, el ETL y el ML viven en la red privada. Es defensa en profundidad y permite cambiar una capa (p. ej. el mapa) sin tocar las demás.

**3. Borrado lógico con historial de cambios.** Con el CRUD, los datos ya no son un histórico inmutable, pero los modelos se entrenaron con ellos. Si eliminar destruyera el registro, no se podría auditar ni reproducir un entrenamiento, y las predicciones quedarían sin respaldo. Con `eliminado` + `historial_robo` + la vista `v_accidentes_activos`, el usuario ve el efecto de borrar, el sistema conserva la evidencia y un error se puede revertir con «restaurar». El costo es almacenamiento adicional y disciplina de filtrar siempre por la vista.
