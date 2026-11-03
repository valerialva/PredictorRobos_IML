# SC-008 · Evidencia

Una sección por capa: comando, resultado **antes** (pruebas en rojo), resultado **después** (verde, contra el stack real) y commit. Plan: L1 CSV, L2 corte dinámico y universo, L3 modelos por grupo de horizonte, L4 calendario y vecindad, L5 evaluación por horizonte, L6 registro de corridas, L7 gobierno de activar, L8 API con `pasos`.

Inicio: 2026-11-03 · Rama `feat/sc-008-multihorizonte` (desde `feat/sc-007-saneamiento`). Cambio respecto al plan: la migración es la `0008` (la `0007` ya existe).

## L2 · Corte dinámico (D23) y universo de colonias (R18, D24)

**Comando:** `docker compose run --rm pipeline python -m pytest tests/test_corte_universo.py -q` (pruebas nuevas, escritas antes).

| | Resultado |
|---|---|
| Antes (rojo) | `12 failed`: `config.protocolo` y `ev.colonias_conocidas` no existían; con el corte `2026-09-30` septiembre salía `descartado`; la validación veía las colonias 98 y 99 (primer robo en 2025 y 2026). |
| Después (verde) | `12 passed`; suite completa del pipeline `224 passed` (212 de antes + 12), contra `riesgo_robos_test`. |

**Cambios:** `config.PRUEBA` pasa a `PRUEBA_INICIO` y `config.protocolo(corte)` (solo se mueve el final de la prueba; entrenamiento, validación y D21 intactos); `evaluar.particion(..., corte)`; `evaluar.colonias_conocidas` y `en_universo`: la validación usa las colonias con robos hasta 2024-12-31 y la prueba y las predicciones, hasta 2025-12-31 (en `evaluar`, `evaluar_prueba`, `modelos.correr` y `predecir.ejecutar`). `version_modelo.periodo_eval_fin` guarda el corte real.

**Sin cambio de hash:** el panel no cambia (el universo se aplica al evaluar), así que `hash_panel` y `HASH_ALGORITMO` siguen igual; las versiones 34 y 35 quedan como están.

**Límite:** el universo se calcula sobre las filas con historia (desde 2020-01-29 en día), no sobre el panel completo.

## L3 · Modelos directos por grupo de horizonte (D25)

**Comando:** `docker compose run --rm pipeline python -m pytest tests/test_horizonte.py -q` (42 pruebas nuevas, escritas antes).

| | Resultado |
|---|---|
| Antes (rojo) | `ImportError: cannot import name 'horizonte' from 'pipeline'` (la colección falla: no existían `horizonte`, `pasos` ni `GRUPOS_HORIZONTE`). |
| Después (verde) | `42 passed`; suite completa del pipeline `266 passed` (224 + 42). |

**Cambios:** `config.GRUPOS_HORIZONTE` (día `1, 2-7, 8-14, 15-28, 29-70`; semana `1, 2-3, 4-6, 7-10`) y `PASOS_MUESTRA = 3`. `variables.construir_variables(panel, g, pasos=h)`: origen t-h (rezago k = conteo k-1 periodos antes del origen; la suma de w termina en el origen); con `pasos=1` el resultado es idéntico al anterior (prueba). `baseline.media_movil`, `mismo_dia_semana` (empieza en el primer múltiplo de 7 que no pasa del origen) y `agregar_baselines` aceptan `pasos`. Nuevo `pipeline/horizonte.py`: `grupo_de`, `pasos_muestra` (mínimo, medio, máximo) y `variables_por_pasos` (filas apiladas con la columna `pasos`). `modelos.candidato/crear/columnas_modelo` aceptan `con_pasos`.

**No-fuga:** pruebas que alteran todos los datos posteriores a t-h y comprueban que variables y baselines de t no cambian (día: h = 1, 3, 7; semana: h = 1, 2, 5; mismo día: h hasta 15).

**Medición con datos reales** (base real, corte automático, entrenamiento con universo R18; un solo ajuste por modelo, con `pasos_muestra`):

| Grupo | Pasos | Filas apiladas | Entrenamiento | Armado | Poisson | HGB | RSS pico |
|---|---|---|---|---|---|---|---|
| día 2-7 | 2, 4, 7 | 7.0 M | 5.1 M | 42 s | 136 s | 311 s | 4.5 GB |
| día 29-70 | 29, 49, 70 | 6.9 M | 5.0 M | 29 s | 15 s | 251 s | 4.5 GB |
| semana 4-6 | 4, 5, 6 | 0.99 M | 0.72 M | 6 s | 4 s | 121 s | 1.0 GB |

**Hallazgo:** la rejilla de HGB (16 combinaciones, D21) a ~250-310 s cada una son ~70-80 min por grupo de día, y hay 4 grupos de día con más de un paso. Con 3 pasos de muestra la memoria llega a 4.5 GB. **Decisión pendiente para L5:** reducir el costo (p. ej. 2 pasos de muestra y/o rejilla de HGB reducida en los grupos de más de un paso, con la regla D21 sin cambio). No se hizo en L3.

**Fuera de L3 (se mueve a L5 y L8):** `predecir` no escribe predicciones por paso hasta la migración `0008` (`prediccion_riesgo.pasos`); `evaluar` agrupa por periodo y con filas apiladas debe agrupar por (periodo, pasos).

## L5 · Evaluación por grupo de horizonte (D21 intacta)

**Decisión del usuario (2026-11-03):** 2 pasos de muestra (el mínimo y el máximo del grupo) y rejilla corta de HGB en los grupos de varios pasos (4 combinaciones: aprendizaje 0.1, 100 iteraciones, hojas 15 y 31, con y sin pesos de clase). Poisson y logística conservan su rejilla completa; el grupo de un paso conserva las 16 de HGB.

**Comando:** `docker compose run --rm pipeline python -m pytest tests/test_evaluar_grupo.py -q` (14 pruebas nuevas, escritas antes).

| | Resultado |
|---|---|
| Antes (rojo) | `9 failed, 5 passed`: sin `modelos.rejilla`, `por_pasos`, `oficial_<g>_<a>-<b>.json`, `reporte.tabla_por_pasos` ni `importancia_permutacion(con_pasos)`; `PASOS_MUESTRA` valía 3. |
| Después (verde) | `14 passed`; suite completa del pipeline `297 passed` (266 + 14 de L5 + 17 de L4). |

**Cambios:** `evaluar.metricas_por_periodo` y `_resultado` aceptan filas apiladas (columna `pasos`): cada paso se mide aparte y se promedia por periodo; el resultado trae `por_pasos`. `evaluar` y `evaluar_prueba` no cambian de regla: D21 (`cumple_regla`, `MESES_A_GANAR = 8`, `KS = (10, 20, 50)`) se aplica al resultado del grupo, y una prueba fija esos valores. `modelos.correr(..., grupo)` decide dentro del grupo; `oficial_<g>_<a>-<b>.json` y los artefactos llevan el grupo; `modelos --granularidad --grupo` corre un grupo y escribe `reporte_modelos_parcial.md` (el completo, `reporte_modelos.md`, solo sin filtros). El reporte trae un apartado por grupo con la tabla de degradación por paso.

**Corrida real** (`python -m pipeline.modelos --granularidad semana --grupo 2-3`, base real, corte 2026-08-31, hash `79f3db081775`; solo escribe artefactos y reporte, nada en la base):

| Modelo | Promedio de Recall@K (validación 2025) | Meses ganados al mejor baseline |
|---|---|---|
| MEDIA_MOVIL_8 (mejor baseline) | 0.184 | — |
| HGB | 0.173 | 3 de 12 |
| LOGISTICA | 0.172 | 2 de 12 |
| POISSON | 0.171 | 2 de 12 |

Ningún candidato cumple D21: el baseline sigue como oficial en ese grupo. Degradación entre el paso 2 y el 3: HGB 0.173 → 0.173, media móvil de 8 semanas 0.186 → 0.181. Los resultados quedaron fuera de git (`artefactos/` está ignorado y el reporte parcial se borró). **No se corrieron aún los otros grupos** (los de día tardan más: ~4 ajustes de HGB de unos 250-310 s cada uno).

## L4 · Variables de calendario y vecindad (D26)

**Comando:** `docker compose run --rm pipeline python -m pytest tests/test_calendario_vecindad.py -q` (17 pruebas nuevas, escritas antes).

| | Resultado |
|---|---|
| Antes (rojo) | `ImportError: cannot import name 'calendario' from 'pipeline'` (la colección falla). |
| Después (verde) | `17 passed`; suite completa `297 passed`. |

**Cambios:** `pipeline/calendario.py` (festivos de México, `agregar_calendario`; día: fin de semana, quincena, festivo, víspera, semana del mes; semana: festivos y quincenas dentro de la semana), `pipeline/vecindad.py` (`vecinos` con `BallTree` haversine de `scikit-learn`, ya instalado; `agregar_vecindad`: suma de los vecinos en las ventanas que terminan en el origen t-h, `sin_vecinos`), `config.K_VECINOS = 5` y `columnas_variables(g, ampliadas=True)`. El catálogo de D18 no cambia (prueba). Sin dependencias nuevas.

**No-fuga:** cambiar los conteos de los vecinos después del origen no altera `vec_suma_w` (día y semana, h = 1 y 3); el calendario no cambia si cambian los conteos.

**Pendiente (L6):** leer las coordenadas con `pipeline_ml` exige la vista `v_colonia_vecindad` (migración `0008`); hasta entonces `ampliadas` solo se usa en pruebas. La comparación con y sin variables ampliadas en el reporte de cada grupo entra cuando exista esa lectura (D26 dice que un candidato las usa solo si D21 lo respalda).

## L6 · Registro de corridas y migración 0008

**Cambio respecto al plan:** una migración por capa en vez de una sola. La `0008` (esta capa) trae `corrida_pipeline`, `v_colonia_vecindad` y las columnas de `version_modelo`; `activacion_modelo`, el índice de activa por grupo y el cambio de permisos de `pipeline_ml` van en la `0009` (L7), y `prediccion_riesgo.pasos` con la vista `v_ranking_activo` en la `0010` (L8). Así `pipeline.activar` y la API no se rompen entre capas. `version_modelo.id_corrida` se descartó: la corrida de `predecir` anota en `resultado` las versiones que creó (alcanza para L7).

**Comando:** `docker compose run --rm pipeline python -m pytest tests/test_corridas.py -q` (24 pruebas nuevas, escritas antes).

| | Resultado |
|---|---|
| Antes (rojo) | `ImportError: cannot import name 'corridas' from 'pipeline'` (la colección falla). |
| Después (verde) | `24 passed`; suite completa del pipeline `321 passed` (297 + 24). |

**Cambios:**
- `0008`: `corrida_pipeline` (módulo, granularidad, grupo, hash del dataset y del algoritmo, semilla, corte, parámetros, resultado, estado OK/ERROR, error, tiempos) con `GRANT SELECT, INSERT` a `pipeline_ml` (sin `UPDATE`, `DELETE` ni `TRUNCATE`: una prueba lo comprueba) y `SELECT` a `claude_lector`; `v_colonia_vecindad` (id y coordenadas de las colonias activas con punto; `pipeline_ml` sigue sin leer `colonia`); `version_modelo.horizonte_min/horizonte_max` (con CHECK de rango) y `version_dataset` de 64 caracteres (se recrea `v_ranking_activo`, que depende de esa columna). `downgrade` completo.
- `pipeline/corridas.py`: `registrar(modulo, granularidad, grupo, parametros)` anota una fila al terminar (OK) o al fallar (ERROR, y relanza el error), en una conexión propia que confirma: una corrida que revierte su transacción igual queda anotada (prueba). Los NaN e infinitos del resultado pasan a `null` (lo encontró la prueba de los módulos: `jsonb` rechaza `NaN`).
- Los seis módulos (`panel`, `diagnostico`, `reporte`, `evaluar`, `modelos` —una corrida por grupo— y `predecir`) registran su corrida; una prueba por módulo comprueba que queda una fila aunque falle con los pocos datos de prueba.
- `vecindad.leer_coordenadas` lee de la vista; `predecir` guarda el hash completo en `version_dataset` (la prueba que esperaba 30 caracteres se actualizó) y acepta `horizonte_min/max`.

**Contra el stack real:**

| Paso | Resultado |
|---|---|
| `alembic downgrade -1` y `upgrade head` en la base de prueba | los dos pasos corren sin error (reversible) |
| `alembic upgrade head` en la base real | `0007 -> 0008` |
| Después de migrar | `v_ranking_activo` sigue sirviendo las versiones activas 34 (DIA, 237,412 filas) y 35 (SEMANA, 34,055); `v_colonia_vecindad`: 1,082 colonias |
| `python -m pipeline.panel --granularidad dia` (real) | fila 1 de `corrida_pipeline`: `PANEL`, `DIA`, `OK`, hash `6a6e28af6d82`, `hash_algoritmo` 2, semilla 42, corte 2026-08-31, 39,874 registros en el panel |

**Observación:** la base real sigue con datos hasta 2026-08-31 (el corte automático); aún no están cargados los de septiembre que menciona el SC-008.

## L7 · Gobierno de activar (SC-004, D28) · migración 0009

**Comandos:** `scripts/prueba_riesgo.sh` (base de prueba; ahora con la sección «SC-008 L7») y `docker compose run --rm pipeline python -m pytest tests/test_permisos.py -q`.

| | Resultado |
|---|---|
| Antes (rojo) | `scripts/prueba_riesgo.sh`: `49 FALLAS`, 181 correctas (`/modelos`, `/modelos/activar` y `/modelos/activaciones` respondían 404). `pytest tests/test_permisos.py`: `4 failed` (pipeline_ml podía activar, `pipeline.activar` existía, sin `activacion_modelo`, sin `resumen_corrida`). |
| Después (verde) | `scripts/prueba_riesgo.sh`: `TODO OK`, 230 correctas (173 de antes + 57 nuevas); `pytest` del pipeline `321 passed`. |

**Cambios:**
- `0009`: tabla `activacion_modelo` (corrida, usuario, motivo de al menos 10 caracteres, versiones activadas y previas); el índice único de activa pasa a `(granularidad, grupo de horizonte)`; `pipeline_ml` pierde `UPDATE (es_activa)`. `downgrade` completo (probado). Se elimina `pipeline/pipeline/activar.py` y `tests/test_activar.py` (su cobertura pasa a la API).
- API (`api/app/routers/modelos.py`): `GET /v1/modelos` (`ANALISTA` y `ADMIN_DATOS`: juegos con versiones y métricas, sin hiperparámetros), `POST /v1/modelos/activar` (`ADMIN_DATOS`) y `GET /v1/modelos/activaciones` (`ADMIN_DATOS`).
- `predecir` anota `resultado.versiones` en su corrida (`resumen_corrida`); los datos de prueba (`scripts/datos_prueba_riesgo.sql`) traen once corridas y cinco versiones de más para los casos.

**Casos que cubre el script (todos sin cambiar lo activo, salvo los que activan):** 401 sin sesión; 403 para `MANDO` y `ANALISTA` en activar y en activaciones; 422 con motivo corto, sin motivo o campo extra; 404 con corrida inexistente, que no es de `predecir` o con error; 409 con versión faltante (nombra la 999999), versión sin prueba medida, grupos con hueco, grupos que se traslapan, juego sin versiones, juego ya activo; activar el juego de día; activar día y semana; otro juego de día reemplaza al anterior y deja la semana; volver al anterior. Después de cuatro activaciones: `activacion_modelo` guarda quién y por qué, las versiones previas, y la bitácora tiene cuatro `ACTIVAR_MODELO`.

**Contra el stack real:** `0009` aplicada en la base real; las versiones 34 (DIA) y 35 (SEMANA) siguen activas; `has_column_privilege('pipeline_ml', 'version_modelo', 'es_activa', 'UPDATE')` da `f`; el índice quedó `(granularidad, COALESCE(horizonte_min, 1)) WHERE es_activa`; `activacion_modelo` está vacía; `GET /api/v1/modelos` sin token por nginx da 401.

**Límites:** no se ejecutó una activación en la base real (cambiaría lo que ve el mando) ni `scripts/prueba_api.sh` (necesita la contraseña de los usuarios de la base real, que no está en esta sesión). Las pruebas de activación con grupos contiguos válidos esperan a L8, que es cuando las predicciones por paso permiten activar varios grupos de una granularidad.

## L8 · `pasos` en la API de riesgo y `predecir` por grupo · migración 0010

**Comandos:** `docker compose run --rm pipeline python -m pytest tests/test_predecir_grupo.py tests/test_predecir.py -q` y `scripts/prueba_riesgo.sh`.

| | Resultado |
|---|---|
| Antes (rojo) | `pytest`: `19 failed, 25 passed` (sin `ampliar_panel(..., n)`, `futuro_del_grupo`, `pasos` en la tabla y en la base, identificador y archivos por grupo, `resumen_corrida` por juego). `scripts/prueba_riesgo.sh` no llega a las comprobaciones: los datos de prueba nuevos usan la columna `prediccion_riesgo.pasos`, que aún no existe (la carga se detiene con error de columna). |
| Después (verde) | `pytest` del pipeline `337 passed` (321 + 16 nuevas, y 5 ajustadas); `scripts/prueba_riesgo.sh`: `TODO OK`, 284 correctas (230 + 54 nuevas). |

**Migración `0010`:** `prediccion_riesgo.pasos` (smallint, por defecto 1, `CHECK pasos >= 1`); la unicidad pasa a `(versión, colonia, fecha, horizonte, pasos)`; `v_ranking_activo` se recrea con `pasos` y solo muestra las predicciones cuyo `pasos` cae en el grupo (`horizonte_min` a `horizonte_max`) de la versión activa (las versiones sin grupo son de un paso). `downgrade` probado (borra las predicciones de más de un paso, que el esquema anterior no distingue).

**API:** `GET /riesgo/ranking`, `/riesgo/mapa` y `/riesgo/colonias/{id}` aceptan `pasos` (por defecto 1: la respuesta no cambia salvo el campo nuevo `pasos`; 422 con 0, no numérico o más de 70 en día / 10 en semana; 404 en español si ese paso no tiene predicciones del modelo activo, con la fecha y el rango disponibles). `GET /modelos/activo` trae un modelo por granularidad y grupo, con `pasos_desde` y `pasos_hasta`; el front actual sigue usando el de un paso (va primero) y no cambia.

**Pipeline:** `predecir` corre por grupo: `ejecutar(..., grupo)` entrena y mide el modelo directo con los pasos de muestra y predice, para cada paso h del grupo, el periodo C + h (C = último dato) con las variables y los baselines de ese origen (`futuro_del_grupo`: solo usa la cola del panel que alcanza para las ventanas; una prueba la compara con el cálculo sobre el panel completo). Versión por grupo (`dia2-7-<hash>`, 20 caracteres como máximo); el grupo de un paso es la versión de siempre. Todos los grupos de una granularidad van en una transacción y en una sola corrida (`resultado.versiones` es el juego que activa `POST /modelos/activar`). `--grupo` limita la corrida y escribe `reporte_final_parcial.md`; el reporte final trae un apartado por grupo.

**Activar con grupos (lo que L7 dejó pendiente):** el script activa el juego C12 (paso 1 y pasos 2 a 7, contiguos): `/modelos/activo` trae dos modelos de día (`pasos_desde` 1 y 2), el ranking sin `pasos` es el de 2026-02-05 (6 colonias, `pasos` 1), el paso 2 es el de 2026-02-07 y el 3 el de 2026-02-08; el paso 5 (dentro del grupo, sin predicciones) y el 8 (ningún modelo activo) dan 404; la base rechaza una predicción repetida del mismo paso y `pasos = 0`.

**Contra el stack real:**

| Paso | Resultado |
|---|---|
| `alembic downgrade -1` y `upgrade head` en la base de prueba; `upgrade head` en la real | corre sin error (`0009 -> 0010`) |
| `v_ranking_activo` en la base real | `DIA` pasos 1: 237,412 filas; `SEMANA` pasos 1: 34,055; las versiones 34 y 35 siguen activas |
| `futuro_del_grupo` con el panel real (corte 2026-08-31), solo lectura | día: 973 filas (paso 1), 5,838 (2-7, 3.5 s), 6,811 (8-14), 13,622 (15-28), 40,866 (29-70, 29 s); semana: 973, 1,946, 2,919 y 3,892; los objetivos empiezan en 2026-09-01 (día) y 2026-08-31 (semana) y el último día es 2026-11-09 |

**Límites:** no se corrió `predecir` por grupo contra la base real: necesita `pipeline.modelos` en todos los grupos (los de día tardan horas) y escribiría versiones y 70 días de predicciones por colonia. Tampoco hay datos de septiembre en la base real todavía.

## L1 · Importación de CSV con hash por archivo

**Comando:** `scripts/prueba_riesgo.sh` (API de prueba y base `riesgo_robos_test`; nunca la real), sección «SC-008 L1».

| | Resultado |
|---|---|
| Antes (rojo) | `54 FALLAS`, 294 correctas: `POST /accidentes/importar-csv` respondía 405 y `GET /lotes` 404. |
| Después (verde) | `TODO OK`, 348 correctas (294 + 54 nuevas); a la primera. |

**Cambios** (`api/app/routers/importar.py`, esquemas nuevos en `schemas.py`; sin migración ni dependencias nuevas):
- `POST /v1/accidentes/importar-csv?nombre_archivo=` (`ANALISTA` y `ADMIN_DATOS`; `MANDO` 403): cuerpo `Content-Type: text/csv` (otro tipo, 415; más de 1 MB, 413; sin `python-multipart`). Columnas `fecha_hecho, tipo_robo (clave), colonia, forma_accion`; acepta BOM, CRLF y mayúsculas o minúsculas; las demás columnas se ignoran y se reportan (`columnas_ignoradas`), y **la calle nunca se lee ni se guarda**.
- El hash SHA-256 del contenido va en `lote_carga.hash_archivo` (único): el mismo archivo da 409 con el lote que ya lo cargó.
- Validación fila por fila, un motivo por fila: fecha inválida, fecha futura (hora de México), tipo desconocido, colonia no encontrada (nombre o alias; no se crean registros `SIN_COLONIA`), forma de acción inválida, fila incompleta. Las filas válidas entran en una sola transacción como origen `CSV` con su lote, su `fila_origen`, `requiere_verificacion` en falso y un `CREAR` en `historial_robo` del usuario que importó; también una fila `IMPORTAR_CSV` en `bitacora_auditoria`.
- Sin filas válidas (todas rechazadas, solo encabezado, falta una columna, archivo vacío): 422 y **no se crea lote**, así el hash no se quema y se puede enviar el archivo corregido.
- Respuesta 201: `id_lote`, `leidas`, `insertadas`, `rechazadas`, `rechazos` (los primeros 200 con fila y motivo) y `rechazos_omitidos`.
- `GET /v1/lotes` (`ANALISTA` y `ADMIN_DATOS`): lotes con conteos, estado y quién cargó; sin el hash.

**Lo que comprueba el script:** 401 sin sesión y 403 para `MANDO` (importar y listar); 415, 413, falta una columna, solo encabezado, ninguna fila válida (dos veces: sigue 422, no 409) sin guardar nada; archivo válido de 4 filas con columna `calle` (4 insertadas, `columnas_ignoradas` = `["calle"]`, el texto de la calle no aparece en ninguna respuesta); el mismo archivo otra vez → 409; archivo con BOM y CRLF; archivo con 6 rechazos distintos (insertadas 2, rechazadas 6, leídas 8, filas 2 y 7 con su motivo); 3 lotes y 7 registros `CSV`, cada uno con lote, fila de origen, colonia validada y forma de acción; el lote anota 8/2/6; 7 altas del analista en el historial; 3 importaciones en la bitácora; el listado `origen=CSV` trae 7 y ningún campo de calle; `GET /lotes` sin hash; tras importar con un modelo activo, `datos_modificados_desde_entrenamiento` pasa a `true`.

**Contra el stack real:** la API recargó el router nuevo (`GET /api/v1/lotes` sin token por nginx da 401) y la base real no tiene lotes `CSV`: no se importó nada ahí.

**Nombre del endpoint:** `docs/pendientes.md` y el diseño de la API (A5) hablaban de `POST /accidentes/importaciones`; se usó `importar-csv`, el del plan aprobado. Lo que sigue pendiente de ese punto es `PUT /accidentes/{id}`.
