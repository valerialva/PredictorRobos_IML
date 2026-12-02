# Solicitudes de cambio

Registro de cambios pedidos por el cliente que no están en `docs/planProyecto.docx` (fuente de verdad del alcance). Cada solicitud lleva folio `SC-NNN`, descripción, impacto y estado.

**Estados:** Registrada → Plan aprobado → En implementación → Implementada → Verificada (o Descartada).

| Folio | Resumen | Fecha | Estado |
|---|---|---|---|
| SC-001 | Marca «requiere verificación» en accidentes | 2026-11-02 | Verificada (2026-11-02) |
| SC-002 | Un accidente eliminado no se modifica; no se restaura con colonia o tipo inactivos (RN4) | 2026-11-02 | Verificada (2026-11-02) |
| SC-004 | Activar una versión de modelo sin autenticación ni bitácora | 2026-11-02 | Implementada en el SC-008 L7 (2026-11-03); pendiente de verificar con el stack real completo |
| SC-005 | El mapa, el ranking y el detalle de colonia muestran el riesgo del modelo activo, no datos simulados | 2026-11-03 | Verificada con la base de prueba (2026-11-03) |
| SC-007 | Saneamiento: arranque, seguridad de la API, aislamiento y reproducibilidad del pipeline (R9, R10, R12–R17, R19, R20) | 2026-11-03 | Verificada contra el stack real (2026-11-03) |
| SC-008 | Reentrenar con los horizontes nuevos y los datos de septiembre; corregir el universo de colonias (R18) | 2026-11-03 | Implementada (2026-11-04); verificada con la base de prueba; falta correrla con los datos de septiembre en la base real |
| SC-009 | Front: assets locales, mapa Leaflet con círculos, dashboard general y de colonia, calendario semanal, comparación de modelos, insignia de entrenamiento y CSS compartido del botón | 2026-11-03 | Implementada y verificada con la base de prueba (2026-11-03) |
| SC-010 | Cierre v1.0: pruebas de API y smoke del front, CI, actualización de docs (reporte de estado, CLAUDE.md, `.drawio`, guía de interpretación), plan v1.2 y reporte académico | 2026-11-03 | Plan aprobado (2026-11-03); sin etiqueta `v1.0` hasta confirmación |
| SC-012 | Mejorar los modelos para que alguno supere al baseline (D21): memoria larga, candidato HGB_POISSON y confirmación en otra ventana | 2026-11-04 | Implementada y medida en día (2026-11-04); semana conserva el baseline; versiones 87–91 inactivas, sin activar |
| SC-017 | Front: mapa por zonas hexagonales (por defecto, con interruptor a puntos) y calendario de Día que usa el grupo de 1 paso | 2026-12-01 | Implementada; probada la geometría, pendiente revisión visual con sesión |
| SC-018 | API: los ids fuera de rango ya no dan 500 y los errores 422 de tipo y de largo salen en español (DEF-01 y DEF-02 de la matriz de pruebas) | 2026-12-02 | Implementada y verificada con la base de prueba; sin publicar en Azure |

---

## SC-001 · Marca «requiere verificación» en accidentes

- **Fecha de registro:** 2026-11-02
- **Solicitante:** cliente
- **Estado:** Verificada (2026-11-02)
- **Implementación:** migración `0003`, API, `accidentes.html` y pruebas en `scripts/prueba_api.sh`; un commit por capa en `feat/estructura-base-docker`.

### Descripción

Texto del cliente: «Al registrar o modificar un accidente, el analista necesita marcarlo como "requiere verificación" cuando el dato de colonia o fecha es dudoso, y poder filtrar por esa marca en el listado.»

La marca es **informativa**: no cambia el análisis, el ranking, el ETL ni el modelo. No se limpia sola al corregir fecha o colonia; el analista la quita a mano.

### Impacto

| Capa | Cambio |
|---|---|
| Base de datos | Columna `robo_reportado.requiere_verificacion` BOOLEAN NOT NULL DEFAULT false (los registros existentes quedan en `false` y siguen válidos). Migración Alembic `0003`. La vista `v_accidentes_activos` expone la columna (no usa `SELECT *`, así que hay que reescribirla). |
| API | `AccidenteCrear` (opcional, por defecto `false`), `AccidenteActualizar` (PATCH, no admite `null`) y `AccidenteSalida`. Nuevo filtro `requiere_verificacion` en `GET /accidentes`. El campo entra en los valores anterior/nuevo de `historial_robo`. Permisos sin cambio: crear y modificar siguen siendo `ANALISTA` y `ADMIN_DATOS`; `MANDO` solo lo ve. |
| Front (`accidentes.html`) | Casilla en el formulario de alta y modificación, indicador en la lista y en el detalle, filtro en el formulario de filtros, y etiqueta en el historial. |
| Pruebas | Casos nuevos en `scripts/prueba_api.sh`, escritos antes de la implementación. Verificación manual en navegador con los tres roles. |
| Documentación | `schema_riesgo_robos.sql`, `Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md` (diccionario, vista, API), `CLAUDE.md`, `docs/pruebas.md`. |
| Sin impacto | ETL, seed, ranking/riesgo simulado, mapa, rol `claude_lector` (la vista conserva sus permisos). |

### Notas de alcance

- RN3 («solo los 4 campos de la encuesta son editables») pasa a 5 campos editables. El plan en `docs/planProyecto.docx` no se modifica desde aquí; queda por actualizarlo con el responsable del documento.
- Fuera de alcance: motivo o comentario de la duda, quién marcó (el historial ya guarda al usuario que actuó), marcar por CSV o ETL, y excluir marcados del análisis.

---

## SC-002 · Un accidente eliminado no puede modificarse; primero debe restaurarse (RN4)

- **Fecha de registro:** 2026-11-02
- **Solicitante:** cliente
- **Estado:** Verificada (2026-11-02)

### Descripción

Texto del cliente: «Un accidente eliminado no puede modificarse; primero debe restaurarse.»

**Revisión previa:** la API ya cumplía la regla: `PATCH /accidentes/{id}` sobre un eliminado responde 409 («El accidente {id} está eliminado; restáurelo antes de modificarlo.»). Se acordó añadir una segunda regla de integridad del borrado lógico: **no se restaura un accidente cuya colonia o tipo de robo estén inactivos** (409, «reactive la colonia {id} primero»). Ambas quedan como RN4 en `docs/reglas_negocio.md`.

### Impacto

| Capa | Cambio |
|---|---|
| API | `POST /accidentes/{id}/restaurar` valida colonia y tipo activos antes de restaurar (409 en español). `PATCH` sin cambio. |
| Pruebas | `scripts/prueba_api.sh`: mensaje del 409 en `PATCH` sobre eliminado, `PATCH` 200 tras restaurar, y bloque RN4 (restaurar con colonia inactiva → 409, reactivar → 200). El historial de la prueba pasa de 4 a 5 filas. |
| Front | Sin cambio: `accidentes.js` ya muestra el mensaje de la API en un toast y recarga la lista en `restaurar()`. Verificado en navegador como `ADMIN_DATOS`: restaurar un accidente con colonia inactiva muestra «No se puede restaurar el accidente 56736: reactive la colonia 1160 primero.», cierra el modal y recarga la lista (el registro sigue eliminado). |
| Documentación | `docs/reglas_negocio.md` (nuevo). |
| Sin impacto | Base de datos, migraciones, ETL, riesgo. |

### Notas de alcance

- Un tipo de robo no tiene endpoint de baja, así que el 409 por tipo inactivo no tiene prueba automática.

---

## SC-004 · Activar una versión de modelo sin autenticación ni bitácora

- **Fecha de registro:** 2026-11-02
- **Solicitante:** equipo del proyecto
- **Estado:** Registrada

### Descripción

`python -m pipeline.activar --version <id>` pone `version_modelo.es_activa` en verdadero para esa versión y en falso para las demás **del mismo horizonte** (hay una activa por `DIA` y otra por `SEMANA`, desde SC-005), en una sola transacción. Hoy **no hay autenticación ni bitácora**: lo puede ejecutar cualquiera que tenga acceso a `docker compose run` con el rol `pipeline_ml`, y el cambio no registra quién lo hizo ni cuándo (`bitacora_auditoria` no existe en la práctica, ver R12 a R14 de `docs/pendientes.md`). `es_activa` decide qué ranking lee el panel, así que activar una versión cambia lo que ve el mando.

### Impacto (propuesto)

| Capa | Cambio |
|---|---|
| Pipeline | El comando seguiría igual; haría falta pedir una identidad (por ejemplo, un usuario `ADMIN_DATOS` autenticado) y escribirla en la bitácora. |
| API | Un `POST /modelo/versiones/{id}/activar` con rol `ADMIN_DATOS`, que sustituya al comando y escriba en `bitacora_auditoria`. |
| Base de datos | Usar `bitacora_auditoria` (ya definida) para registrar usuario, versión anterior y nueva, y fecha. |
| Mientras tanto | Activar solo después de revisar `docs/ml/reporte_final.md`; las versiones nacen con `es_activa` en falso. |

---

## SC-005 · El mapa, el ranking y el detalle de colonia muestran el riesgo del modelo activo

- **Fecha de registro:** 2026-11-03
- **Solicitante:** cliente
- **Estado:** Verificada con la base de prueba (2026-11-03). En la base real no hay modelo activo todavía (SC-004).

### Descripción

Texto del cliente: «El mapa, el ranking y el detalle de colonia deben mostrar el riesgo calculado por el modelo activo, no datos simulados.»

**Revisión previa:**
- `GET /predicciones` y `GET /modelo/estado` devuelven un ranking fijo de 8 colonias marcado como simulado (`api/app/routers/riesgo.py`); `dashboard.js` los usa y `index.html` muestra el aviso «Datos de riesgo simulados».
- `v_ranking_activo` está en el diseño A5 pero no existe en la base; solo existe `v_accidentes_activos`.
- Ya hay predicciones reales en `prediccion_riesgo` (versiones 34 `DIA` y 35 `SEMANA`, baseline de media móvil, generadas por `pipeline.predecir`), ambas con `es_activa` en falso. Activarlas es un paso aparte (`pipeline.activar`, SC-004).
- `version_modelo` admite una sola versión activa en toda la tabla; con `DIA` y `SEMANA` por separado, el dashboard solo podría mostrar uno de los dos horizontes (pendiente de decidir).

### Impacto

| Capa | Cambio previsto |
|---|---|
| Base de datos | Migración `0006`: vista `v_ranking_activo` (solo el modelo activo; colonia, coordenadas, fecha, horizonte, índice, nivel, posición, `en_top_k`, modelo y versión; sin hiperparámetros). Posible cambio del índice único de versión activa a una por granularidad. |
| API | `GET /riesgo/ranking`, `GET /riesgo/mapa`, `GET /riesgo/colonias/{id}`, `GET /incidencia/series` y `GET /modelos/activo` según A5. Leen de `v_ranking_activo` y `v_accidentes_activos`; no exponen calle ni registros individuales. Respuestas definidas para «sin modelo activo» y «fecha sin predicciones». Los endpoints simulados `/predicciones` y `/modelo/estado` se eliminan o se marcan obsoletos (pendiente de decidir). |
| Front | `dashboard.js` usa los endpoints nuevos. El aviso «Datos de riesgo simulados» se reemplaza por una ficha del modelo (nombre, fecha de entrenamiento, datos hasta qué fecha, advertencia de subregistro y uso responsable); leyenda de niveles; histórico y estimado se distinguen visualmente; el selector de fecha solo ofrece fechas con predicciones; aviso de modelo posiblemente desactualizado cuando `datos_modificados_desde_entrenamiento` es verdadero. |
| Pruebas | Escritas antes (deben fallar) con predicciones sintéticas en una base de prueba, para la vista, los cinco endpoints, los casos de error y la bandera de datos modificados. `scripts/prueba_api.sh` sigue siendo la regresión de la API. |
| Documentación | A5 (endpoints y bandera), `docs/pruebas.md`, `docs/pendientes.md`, `CLAUDE.md` («Estado del repo»). |

### Decisiones del plan (2026-11-03)

- **Sin modelo activo o sin predicciones:** 404 con mensaje en español. Sin modelo activo, `/riesgo/*` y `/modelos/activo` responden 404 («No hay un modelo activo») e `/incidencia/series` sigue respondiendo. Una fecha sin predicciones responde 404 con el rango disponible y no se sustituye por otra; sin fecha se usa la más reciente. `/modelos/activo` devuelve, por horizonte, el rango de fechas con predicciones (ampliación de A5 que alimenta el selector de fecha).
- **Endpoints simulados:** `/predicciones` y `/modelo/estado` se eliminan.
- **`datos_modificados_desde_entrenamiento`:** verdadero si, después de `entrenado_en` del modelo activo, hay una fila en `historial_robo` (alta, modificación, eliminación o restauración) o un lote en `lote_carga` (las cargas del ETL no escriben historial).
- **Versión activa:** una por horizonte (`DIA` y `SEMANA`). Requiere cambiar el índice único de `version_modelo` a una activa por granularidad, y `pipeline.activar` actúa solo sobre la misma granularidad (precisa SC-004).
- **Pruebas:** base de prueba `riesgo_robos_test` con predicciones sintéticas, una API de prueba en un perfil `test` de compose y un script `scripts/prueba_riesgo.sh`, sin dependencias nuevas.
- **Orden de commits:** registro, BD (migración `0006`), pruebas, API, front y documentación.

### Cambios al plan (2026-11-03): granularidad Día/Semana

- **Parámetro `granularidad`:** todos los endpoints de riesgo (`/riesgo/ranking`, `/riesgo/mapa`, `/riesgo/colonias/{id}`) reciben `granularidad` (`dia` o `semana`, por defecto `dia`) en lugar de `horizonte` (`DIA` o `SEMANA`, por defecto `SEMANA`). Las respuestas devuelven `granularidad` en minúsculas. `/incidencia/series` usa los mismos valores en minúsculas (`dia`, `semana`, `mes`; por defecto `mes`). En la base se conservan `DIA` y `SEMANA`.
- **`/modelos/activo`:** devuelve los dos modelos activos (día y semana), cada uno con su propio `datos_modificados_desde_entrenamiento` calculado con su propia fecha de entrenamiento. Sin parámetro de filtro.
- **Front:** un selector Día/Semana. Al elegir Semana, el selector de fecha muestra rangos de lunes a domingo (solo las semanas con predicciones). La ficha del modelo indica qué granularidad se está viendo y muestra el modelo de esa granularidad.
- **Pruebas:** se actualizan primero (`scripts/prueba_riesgo.sh` pasa de `horizonte=DIA` a `granularidad=dia`, y prueba que el valor por defecto es `dia`).
- **Si solo hay un modelo activo:** `/modelos/activo` responde 200 con el que exista. En el front, la opción sin modelo del selector Día/Semana queda desactivada con la nota «Sin modelo activo» y se elige sola la que sí lo tiene; las llamadas de riesgo a la granularidad sin modelo siguen respondiendo 404. Si no hay ninguno, 404 y el dashboard muestra solo el histórico.

### Verificación

`scripts/prueba_riesgo.sh` (156 comprobaciones), `scripts/prueba_api.sh`, `pytest` de `pipeline` (187) y el recorrido en el navegador contra la API de prueba (`docs/pruebas.md`, paso 13). Commits por capa: registro, BD (`0006`), pruebas, API, front y documentación.

---

## SC-007 · Saneamiento (R9, R10, R12–R17, R19, R20)

- **Fecha de registro:** 2026-11-03
- **Solicitante:** cliente
- **Estado:** Verificada contra el stack real (2026-11-03). Evidencia por capa en `docs/saneamiento_evidencia.md`.

### Descripción

Cerrar los riesgos de `docs/pendientes.md` R9, R10, R12, R13, R14, R15, R16, R17, R19 y la parte de seguridad de R20, por capas, con las pruebas escritas antes (deben fallar) y evidencia por paso en `docs/saneamiento_evidencia.md`.

### Fuera de alcance

- Modelo, regla D21 y ventana de prueba: no cambian.
- R18 (universo de colonias): solo se documenta en D8; la corrección es tarea del SC-008 (reentrenar con los horizontes nuevos y los datos de septiembre).
- Insignia de entrenamiento y estilo del botón «Volver al modelo predictivo»: SC-009.
- Cookie `HttpOnly` para el token (R14): límite documentado, no se hace.
- Resto de R20 (texto fijo del reporte, F1 optimista, frame de `evaluar`, validación de `config`): no es seguridad.

### Impacto

| Capa | Cambio |
|---|---|
| 1. Arranque | R9: confirmar la causa; `healthcheck` de `api` y `web` espera a `api` sana. |
| 2. API | R12: `bitacora_auditoria` (sin migración) y 429 a los 5 fallos por minuto por IP o correo. R13: el seed exige `SEED_PASSWORD` y `POST /auth/cambiar-password`. R10: «fecha futura» contra UTC-6 fijo. R14: `POST /auth/logout` y revocación apoyada en `bitacora_auditoria` (ya existía desde la `0001`): sin tabla ni columna nuevas. |
| 3. Pruebas del pipeline | R15: `pytest` contra `riesgo_robos_test`, con guarda que se niega a correr contra otra base. |
| 4. Reproducibilidad | R16: hash sin `etiqueta` y con nombres de columna, `hash_algoritmo` en `hiperparametros`, el hash viejo se acepta al reutilizar las versiones 34 y 35. R17: la prueba se mide una vez por versión (llave = versión, no hash). R19: semilla en todos los reportes; hash y semilla junto a cada artefacto. |
| 5. Seguridad del pipeline | R20: `registrar_version` valida llaves; migración `0007` limita el `UPDATE` de `pipeline_ml` sobre `version_modelo`. |
| Documentación | `pendientes.md`, `CLAUDE.md`, D8 (R18). |

### Verificación

Por capa: pruebas en rojo (salida en la evidencia), luego en verde contra el stack real; `scripts/prueba_api.sh`, `scripts/prueba_riesgo.sh` y `pytest` del pipeline sin regresiones.

### Resultado (2026-11-03)

Cinco commits en `feat/sc-007-saneamiento`: alta, arranque, API, pruebas del pipeline, reproducibilidad y seguridad del pipeline. `scripts/prueba_api.sh` 211 ok, `scripts/prueba_riesgo.sh` 173 ok, `pytest` del pipeline 212 pasadas, todo contra el stack real. Cambió respecto al plan: la bitácora ya existía (no hubo migración para R12 ni R14) y la única migración nueva es la `0007` (permisos de `pipeline_ml`).

### Seguimiento

- **SC-008:** R18 (universo de colonias) y reentrenar con los horizontes nuevos y los datos de septiembre.
- **SC-009:** en el front, la insignia de entrenamiento (la advertencia «El modelo puede estar desactualizado: hubo altas, cambios…», `grep` en `web/`) y el botón «Volver al modelo predictivo» de `accidentes.html`, con el mismo estilo que el botón equivalente de la página principal. No se tocaron en el SC-007.

---

## SC-008 · Horizontes nuevos, corte dinámico, CSV, registro de corridas y gobierno de activar

- **Fecha de registro:** 2026-11-03 · **Plan aprobado:** 2026-11-03 · **Estado:** Implementada (2026-11-04); verificada con la base de prueba. Evidencia por capa (pruebas en rojo y en verde) en `docs/sc008_evidencia.md`. Rama `feat/sc-008-multihorizonte`, un commit por capa.

### Descripción

Texto del cliente: «Reentrenar con los horizontes nuevos y los datos de septiembre; corregir el universo de colonias (R18)». El plan aprobado lo concreta en ocho capas.

### Capas

| Capa | Cambio | Decisión |
|---|---|---|
| L2 | Corte dinámico de la prueba; universo de colonias por entrenamiento (R18) | D23, D24 |
| L3 | Modelos directos por grupo de horizonte: variables y baselines con origen t-h | D25 |
| L4 | Variables de calendario y vecindad (opcionales) | D26 |
| L5 | Evaluación por grupo con D21 intacta; 2 pasos de muestra y rejilla corta de HGB | D27 |
| L6 | `corrida_pipeline` (migración `0008`), `v_colonia_vecindad`, hash completo y grupo en `version_modelo` | |
| L7 | Gobierno de activar (migración `0009`): cierra el SC-004 | D28 |
| L8 | `pasos` en la API de riesgo y `predecir` por grupo (migración `0010`) | D29 |
| L1 | Importación de CSV con hash por archivo y `GET /v1/lotes` | |

### Cambios respecto al plan aprobado

- Tres migraciones (`0008`, `0009`, `0010`) en vez de una, y ninguna es la `0007` (ya existía): una por capa para no romper `pipeline.activar` ni la API entre capas.
- CSV sin `python-multipart`: se recibe como cuerpo `text/csv`. El endpoint se llama `importar-csv`.
- La prueba se mueve solo en su final (D23): entrenamiento, validación y D21 no cambian.
- `PASOS_MUESTRA` pasó de 3 a 2 y la rejilla de HGB se acorta en los grupos de varios pasos (decisión del cliente, 2026-11-03).
- No hay `version_modelo.id_corrida`: la corrida de `predecir` guarda en `resultado.versiones` el juego que se activa junto.

### Fuera de alcance (siguen abiertos)

- Pantallas del front: selector de horizonte, activar un modelo, importar CSV y ver lotes (SC nuevos; el front sigue usando el paso 1).
- Correr `pipeline.modelos` en todos los grupos y `pipeline.predecir` por grupo contra la base real, y cargar los datos de septiembre: tardan horas (grupos de día) y escriben versiones y predicciones a 70 días.
- Que un candidato use las variables ampliadas: falta la comparación con y sin ellas en el reporte de cada grupo (D26).
- `PUT /accidentes/{id}`, cartografía validada, `scripts/prueba_api.sh` contra el stack real (necesita la contraseña de la base real).

### Verificación

`scripts/prueba_riesgo.sh` contra la base de prueba: 348 comprobaciones sin fallas (173 antes del SC-008). `pytest` del pipeline: 337 pasadas (212 antes). `alembic downgrade` y `upgrade` de `0008`, `0009` y `0010` en la base de prueba; las tres aplicadas en la base real, donde siguen activas las versiones 34 y 35.

---

## SC-009 · Front: assets locales, mapa Leaflet, dashboards, calendario semanal y comparación de modelos

- **Fecha de registro:** 2026-11-03 · **Plan aprobado:** 2026-11-03 · **Estado:** Implementada y verificada con la base de prueba (2026-11-03). Rama `feat/sc-009-front`, un commit por capa, pruebas smoke primero y evidencia con capturas en `docs/sc009_evidencia.md`.

### Descripción

Alcance ampliado por el cliente (el registro original solo cubría la insignia y el botón): servir Tailwind, fuentes y Leaflet desde `web/vendor/`; mapa con círculos por colonia; dashboard general con el resumen del ranking; dashboard de colonia con botón de regreso; calendario que marca la semana lunes–domingo en lugar del menú; panel de comparación de modelos; insignia de entrenamiento y CSS compartido para el botón. Las predicciones no cambian.

### Capas

| Capa | Cambio |
|---|---|
| L1 | `scripts/prueba_front.sh` (smoke), primero en rojo |
| L2 | `GET /v1/riesgo/resumen` (el endpoint `GET /ranking/resumen` del pedido no existía; el front no inventa endpoints). Sin migración |
| L3 | `web/vendor/` (Tailwind, fuentes, Leaflet; cada dependencia se aprueba por separado), `web/css/compartido.css`, botón «Volver al modelo predictivo» (no existía), insignia de entrenamiento |
| L4 | Mapa Leaflet con `circleMarker` por colonia |
| L5 | Dashboard general (resumen) y de colonia (botón «Volver al dashboard general») |
| L6 | Calendario que marca la semana a elegir |
| L7 | Panel de comparación de modelos (`GET /v1/modelos`, ANALISTA y ADMIN_DATOS) |
| L8 | Evidencia, `pruebas.md`, `pendientes.md`, `CLAUDE.md` |

### Riesgos aceptados

- **Teselas de OpenStreetMap** (decisión del cliente): única petición externa en ejecución; revela la zona consultada y los mosaicos muestran calles. Constante `TESELAS_URL` (vacía = fondo liso).
- Tailwind se sirve como el script del Play CDN copiado en local (sin build ni Node).

### Fuera de alcance

Activar modelos, importar CSV, selector de horizonte (pasos > 1), cartografía validada y pruebas automatizadas del front más allá del smoke.

## SC-011 · Front: panel derecho con resumen del periodo, histórico de 30 días y calendario único

- **Fecha de registro:** 2026-11-04 · **Plan aprobado:** 2026-11-04 · **Estado:** Implementada; pendiente de la verificación visual del usuario. Rama `feat/sc-011-modelos`.

### Descripción

Las tres columnas (ranking, mapa, panel derecho) están siempre visibles. Sin colonia elegida, el panel derecho se titula «Resumen del periodo» y trae la sección **Predicción** (la franja `resumenGeneral` que había arriba) y, debajo, **Histórico · últimos 30 días** (robos por tipo, por día de la semana y top 5 de colonias, clicable). Con una colonia elegida pasa a «Detalle de la colonia» y el botón «Resumen del periodo» (debajo del índice estimado) regresa al resumen; Esc también. Sale «Volver al dashboard general» del encabezado. En el detalle, «Robos reportados en el periodo» (casi siempre 0, por ser un día o una semana) se reemplaza por **Últimos 30 días** (total, cambio contra los 30 días previos y posición entre las colonias). Día y Semana usan el mismo calendario (`js/calendario.js`, con modo `dia`); desaparece el `<input type="date">`.

### Cambios

| Capa | Cambio |
|---|---|
| API | `GET /v1/incidencia/resumen?id_colonia=&dias=30` (ventana que termina en el último dato cargado; por tipo, por día ISO, top 5, y con colonia `anterior` y `posicion`). Lee `v_accidentes_activos`; todos los roles. Sin migración ni dependencias |
| Front | `index.html`, `js/dashboard.js`, `js/calendario.js`, `js/api.js` |
| Pruebas | `api/app/tests/test_resumen_incidencia.py`, `scripts/prueba_riesgo.sh`, `scripts/prueba_front.sh` |

### Fuera de alcance

Activar modelos, importar CSV, selector de horizonte, cartografía validada.


## SC-012 · Mejorar los modelos para superar al baseline

- **Fecha de registro:** 2026-11-04 · **Plan aprobado:** 2026-11-04 · **Estado:** Implementada y medida en día; semana conserva el baseline. Sin activar. Los primeros commits de este trabajo se etiquetaron «SC-011» antes de que ese folio se asignara al front; el folio correcto es SC-012.

### Descripción
Ningún candidato cumplía D21 (promedio de Recall@K y 8 de 12 meses en validación 2025): quedaban casi idénticos entre sí y por debajo del baseline. Diagnóstico: sus variables solo llegaban a 14 días (día) o 4 semanas (semana), mientras el baseline promedia 28 días u 8 semanas.

### Cambios
- Variables de memoria larga con origen t-h (D30) y candidato `HGB_POISSON`; `predecir` ya no recorta la historia. Regla D21 sin cambios.
- `pipeline.experimentos` (solo validación) y confirmación en 2024 antes de gastar la prueba (D31).

### Resultados
- **Día:** los cuatro candidatos cumplen D21 en los cinco grupos de horizonte (0.173 a 0.182 contra 0.152 a 0.160; 11 de 12 meses o más en casi todos). Confirmación 2024: 12 de 12 meses. Prueba 2026 (una sola medición): 0.153 a 0.157 contra 0.130 a 0.134. Elegidos: POISSON y, en 8–14, LOGISTICA. Versiones 87 a 91, **inactivas**.
- **Semana:** máximo 7 de 12 meses en 2025; la recencia no ayudó; se conserva el baseline.
- Evidencia: `docs/ml/reporte_experimentos_*.md`, `reporte_confirmacion_*.md`, `reporte_modelos_parcial.md`, `reporte_final_parcial.md`.

### Pendiente
- Activar las versiones de día (acción de `ADMIN_DATOS` vía `POST /v1/modelos/activar`).
- Semana y septiembre en la base real.


## SC-013 · Seguridad: Swagger solo en desarrollo y cabeceras en la API

- **Fecha de registro:** 2026-12-02 (implementada en el commit `3804596`, 2026-11-24) · **Estado:** Implementada; desplegada en Azure. **Hallazgos que atiende:** H07, H19 de `docs/seguridad.md`.

### Descripción
`/docs`, `/redoc` y `/openapi.json` estaban abiertos sin sesión y ZAP API marcó la falta de `X-Content-Type-Options` y `Cross-Origin-Resource-Policy` en las respuestas de la API.

### Impacto por capa
- **API (`api/app/main.py`):** `/docs`, `/redoc` y `/openapi.json` solo existen con `ENTORNO=desarrollo` (`DOCS_ACTIVOS`); sin la variable (producción) devuelven 404. Un middleware añade `X-Content-Type-Options: nosniff` y `Cross-Origin-Resource-Policy: same-origin`.
- **Pruebas:** se conservan `test_sin_token_401` y las de roles en `api/app/tests`.
- **BD, front:** sin cambios.

### Decisión aceptada (examen final)
La VM de Azure corre con `ENTORNO=desarrollo` para publicar Swagger (`/api/docs`), porque el examen pide la URL de documentación. Es una excepción deliberada: Swagger no expone datos y los endpoints exigen sesión. Fuera de la VM el valor por defecto sigue cerrando la documentación.

### Verificación
- 2026-12-02: `curl http://68.211.149.2/api/docs` → 200 (esperado, por la decisión anterior); respuestas de la API con `x-content-type-options: nosniff` y `cross-origin-resource-policy: same-origin` (`docs/evidencias/despues/h20-bd-detenida.txt`).
- **No repetido:** ZAP API contra la API con `ENTORNO` de producción (404 en `/docs`) ni las pruebas de 401/403 en esta fecha.

## SC-015 · Seguridad: dependencias actualizadas y contenedores sin root

- **Fecha de registro:** 2026-11-24 · **Estado:** Implementada y verificada en local; sin publicar en Azure. **Hallazgos que atiende:** H01, H02, H04 (parcial), H06, H10 de `docs/seguridad.md`.

### Descripción
La línea base (pip-audit, Trivy) encontró 38 avisos en `pyjwt`, `starlette` y `pytest`, uno de ellos crítico (evasión de autenticación en PyJWT, que firma el token del login). Además `api`, `web` y `pipeline` corrían como root y la imagen de la API incluía `pytest` y `httpx`.

### Impacto por capa
- **API:** `fastapi` 0.115.6 → 0.165.0 (trae `starlette` 1.10.0) y `PyJWT` 2.10.1 → 2.15.1. `requirements-dev.txt` nuevo con `pytest` 9.2.0 y `httpx`; `requirements.txt` solo lleva lo de producción.
- **Despliegue:** `api/Dockerfile` con `USER` sin root (uid 10001), build arg `DEV` (solo `api_test` instala pytest y httpx), `PYTHONDONTWRITEBYTECODE` y caché de pytest apagada. `pipeline/Dockerfile` sin root y `pytest` 9.2.0. `web/Dockerfile` pasa a `nginxinc/nginx-unprivileged:1.31-alpine` (versión fijada) con `USER 101`; **nginx ahora escucha en 8080 dentro del contenedor**: `docker-compose.yml` publica `8080:8080` y `docker-compose.azure.yml` publica `80:8080`.
- **BD y front:** sin cambios.
- **Pruebas:** sin cambios de código; la suite completa se repitió.

### Verificación (2026-11-24)
- `scripts/ci.sh`: **CI: TODO OK** (curl por rol, riesgo con base de prueba, front, `pytest` de la API 19 pasadas y del pipeline 349).
- `docker compose exec api id` → `uid=10001(app)`; `docker compose exec web id` → `uid=101(nginx)`; la API ya no trae `pytest` ni `httpx`.
- pip-audit (`api/requirements.txt`): 38 → **0**. Trivy: `api/requirements.txt` 17 → **0**, `pipeline/requirements.txt` 1 → **0**; Dockerfile: DS-0002 (alto) resuelto. Queda DS-0026 (`HEALTHCHECK`, bajo): falso positivo, `api` lo declara en `docker-compose.yml`. Evidencia en `docs/evidencias/despues/`.

### Límites y pendientes
- Sin `--reload` en producción: ya era así (`docker-compose.azure.yml` y el `CMD` de la imagen); solo el compose de desarrollo lo usa.
- `pipeline` escribe en `artefactos/` y `docs/ml/` (volúmenes). En Docker Desktop (Mac) funciona; en un host Linux cuyo dueño no sea el uid 10001 habría que añadir `user:` en compose.
- Falta desplegar en Azure con el puerto 80→8080 y volver a escanear allí.


## SC-014 · Seguridad: cabeceras, CSP, versión oculta y límite de peticiones en nginx

- **Fecha de registro:** 2026-11-24 · **Estado:** Implementada y verificada en local; sin publicar en Azure. **Hallazgos que atiende:** H03, H04, H05 (y H22, H23 nuevos) de `docs/seguridad.md`.

### Descripción
ZAP baseline encontró 11 advertencias en el front: sin CSP, `X-Frame-Options`, `X-Content-Type-Options` ni `Permissions-Policy`, versión de nginx visible, y nginx sin límite de peticiones (solo el login tenía límite, dentro de la API).

### Impacto por capa
- **Despliegue (`web/nginx.conf`, `web/cabeceras_seguridad.conf`, `web/Dockerfile`):** `server_tokens off`; cabeceras CSP, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, COOP, CORP y HSTS en todas las respuestas (cada `location` incluye el archivo, porque `add_header` no se hereda). `limit_req`: 20 peticiones/s por IP (ráfaga 60) en `/api/` y 60/min (ráfaga 30) en `/api/v1/auth/login`, más holgado que el límite de la API (5 fallos/min, R12), que sigue dando su mensaje y su registro en `bitacora_auditoria`. El 429 de nginx responde `{"detail": "…"}` en español, como la API. El archivo de cabeceras no se sirve (404).
- **Front:** el bloque `<script id="tailwind-config">` de las tres páginas pasó a `js/tailwind-config.js` (login y accidentes) y `js/tailwind-config-dashboard.js` (inicio), porque la CSP no permite scripts en línea. Sin cambios de comportamiento.
- **API, BD:** sin cambios. **Pruebas:** sin cambios de código.

### Verificación (2026-11-24)
- `scripts/ci.sh`: **CI: TODO OK** (`pytest` API 19 y pipeline 349; curl por rol, riesgo y front). Una primera corrida falló en R12 porque el límite de nginx (20/min) cortaba antes que el de la API y devolvía HTML; se subió a 60/min y se añadió el 429 en JSON.
- `curl -I`: cabeceras presentes, `Server: nginx` sin versión. 100 peticiones seguidas al login: 31 pasan y el resto da 429 con JSON. Evidencia: `docs/evidencias/despues/cabeceras-y-limite-sc014.txt`.
- ZAP baseline local: 11 advertencias → 5, 0 fallos (`zap-base-despues.html/.txt`). La página de login se renderiza sin errores de CSP en la consola.

### Límites y pendientes
- `style-src 'unsafe-inline'` queda como riesgo aceptado (Tailwind y Leaflet usan estilos en línea).
- Sin COEP: `require-corp` bloquearía las teselas de OpenStreetMap.
- HSTS no surte efecto mientras la VM de Azure sirva HTTP; requiere TLS.
- **No comprobado en navegador con sesión:** el dashboard (Leaflet) y accidentes con la CSP. Revisar F12 tras iniciar sesión.


## SC-016 · Seguridad: rol de BD con menos privilegio, puertos solo en el anfitrión y variable nueva

- **Fecha de registro:** 2026-11-24 · **Estado:** Implementada y verificada en el stack aislado de `ci.sh`; **pendiente** aplicarla en tu stack real (hace falta `APP_DB_PASSWORD` en `.env`) y en Azure. **Hallazgos que atiende:** H08, H09 y, en parte, H13 de `docs/seguridad.md`.

### Descripción
La API se conectaba con `riesgo`, el dueño de la base: ante una inyección SQL podía crear, alterar o borrar tablas y reescribir la bitácora. Además `db` (5433) y `api` (8000) estaban publicados en todas las interfaces; con `:8000` accesible un cliente podía fijar `X-Real-IP` y evadir el límite de login.

### Impacto por capa
- **BD:** migración `0011_rol_aplicacion`: rol `rol_aplicacion` (sin superusuario, sin crear bases ni roles), `SELECT/INSERT/UPDATE/DELETE` en las tablas y `USAGE/SELECT/UPDATE` en las secuencias, con privilegios por defecto para tablas futuras. **Sin `CREATE` en el esquema.** `historial_robo`, `bitacora_auditoria`, `activacion_modelo` y `corrida_pipeline` solo admiten `SELECT` e `INSERT`; `alembic_version` queda sin acceso. La clave sale de `APP_DB_PASSWORD` (8–64 caracteres). Los roles `claude_lector` y `pipeline_ml` no cambian.
- **API:** `DATABASE_URL` apunta a `rol_aplicacion` (también seed, ETL y carga de ejemplo). Alembic usa `MIGRATIONS_URL` (el dueño) y, si falta, `DATABASE_URL` (`api/alembic/env.py`).
- **Despliegue:** `docker-compose.yml` publica `db`, `api`, `api_test` y `web_test` solo en `127.0.0.1`; `web` (8080) sigue abierto. `docker-compose.azure.yml` ya no publicaba `db` ni `api`. `APP_DB_PASSWORD` es obligatoria (`:?`) y está en `.env.example` y en `scripts/ci.sh`.
- **Pruebas:** `api/app/tests/test_rol_aplicacion.py` (8 casos): la API corre como `rol_aplicacion`; `DROP`, `CREATE`, `ALTER` y `TRUNCATE` fallan; el historial y la bitácora no se pueden actualizar ni borrar.
- **Front:** sin cambios.

### Verificación (2026-11-24)
- `scripts/ci.sh`: **CI: TODO OK** (`pytest` API **27** pasadas, antes 19; pipeline 349; curl por rol, riesgo y front). Evidencia: `docs/evidencias/despues/rol-aplicacion-sc016.txt`.
- `docker compose config`: `db` y `api` con `host_ip: 127.0.0.1`.

### Cómo aplicarla en tu stack real y en Azure
1. Añade a `.env` una línea `APP_DB_PASSWORD=` con 8–64 caracteres (p. ej. `openssl rand -hex 16`). Es una clave nueva: no reutilices otra.
2. `docker compose up -d --build`. La API aplica la `0011` al arrancar y crea el rol con esa clave. Si luego cambias la clave en `.env`, el rol conserva la anterior: hay que ejecutar `ALTER ROLE rol_aplicacion PASSWORD '…'` como dueño.
3. En la VM de Azure, la misma variable en su `.env`; en una Container App, como secreto con `secretref:`.

### Pendiente
- **H13:** confirmar a mano si `.env.example` (línea 5 actual y línea 4 del commit `253b44f`) contiene un valor real; si lo tiene, rotarlo (local y Azure). No pude leer `.env` ni `.env.example` por permisos.
- Aplicarla en Azure y repetir allí los escaneos.

## SC-017 · Mapa por zonas hexagonales y calendario de Día

- **Fecha de registro:** 2026-12-01 · **Estado:** Implementada; falta revisión visual con sesión iniciada.

### Descripción
El mapa de puntos amontonaba las colonias. No hay cartografía validada (21 de 1118 colonias), así que no se hace coroplético por límites: se agrupan las colonias en hexágonos de ~1.4 km (radio 700 m) y cada zona se pinta con el nivel de su índice promedio (cortes del plan). Son agrupaciones aproximadas, no límites oficiales; el tooltip y la leyenda lo dicen. Clic en una zona lista sus colonias y abre el detalle. «Ver puntos / Ver zonas» alterna la vista.
Calendario de Día: `cargarModelos` se quedaba con el último grupo de horizonte (29–70 pasos) y el calendario abría en noviembre sin predicciones; ahora usa el grupo de 1 paso (2026-01-01 a 2026-09-01).

### Cambios
- `web/js/dashboard.js`, `web/index.html`. Sin API, sin dependencias, sin íconos nuevos.

### Pendiente
- Polígonos oficiales de colonias (IMPLAN/INEGI) con `cartografia_validada` para un coroplético real.
- Selector de horizonte (pasos 2–70), sin pantalla aún.

## SC-018 · API: errores de validación en español y sin 500 por ids fuera de rango

- **Fecha de registro:** 2026-12-02 · **Estado:** Implementada y verificada con la base de prueba (`scripts/prueba_riesgo.sh` y `pytest`: 60 pasadas); sin publicar en Azure. **Defectos que atiende:** DEF-01 y DEF-02 de `docs/pruebas/matriz_pruebas_sistema.xlsx` (CP-12 y CP-22).

### Descripción
- **DEF-01:** `POST /accidentes` con `id_tipo_robo` inexistente grande (999999) respondía 500. `tipo_robo.id_tipo_robo` es `smallint` y Postgres lanza `NumericValueOutOfRange`; ningún manejador lo atrapaba. Pasaba igual con un `id_colonia` mayor que un `integer`.
- **DEF-02:** los 422 de tipo y de largo de Pydantic salían en inglés y con el prefijo del campo («id_robo: Input should be a valid integer…»), contra NF-02.

### Cambios
- `api/app/deps.py`: manejador de `DataError` (422 «Un valor numérico está fuera del rango permitido.») y traducción en `_mensaje_validacion` de número entero, número, fecha, largo mínimo y máximo, límites numéricos y JSON inválido. Los demás mensajes no cambian.
- `api/app/tests/test_accidentes.py`: 4 pruebas nuevas (ids fuera de rango y mensajes en español).
- Sin migración, sin dependencias, sin cambios de front.

### Verificación (2026-12-02)
`docs/evidencias/CP-12_CP-22_despues_def01_def02.txt`: tipo 999999 → 422; `/accidentes/abc` → «El campo id_robo debe ser un número entero.»; contraseña corta → «El campo password_nueva debe tener al menos 8 caracteres.»; `pytest` con la base recreada: 60 pasadas.

### Pendiente
- Desplegar en Azure (`04_actualizar_vm.sh`) y repetir `curl` contra la URL pública.
- Otros mensajes de Pydantic poco comunes siguen en inglés (caen al texto genérico).
