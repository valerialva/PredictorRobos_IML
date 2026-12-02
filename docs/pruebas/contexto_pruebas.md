# Contexto para las pruebas de sistema — Riesgo Robos en León

Generado el 2026-11-30 (rama `feat/entrega-2p`) solo leyendo documentación, `api/app/seed.py`, `api/app/tests/` y `scripts/prueba_*.sh`. No se cambió código ni datos. Sustituye a la versión del 2026-11-25.

Documentos leídos: `CLAUDE.md`, `README.md`, `docs/planProyecto.docx` (v1.2) y `docs/planProyecto_v1.1.docx` (el plan no tiene `.md`; se extrajo el texto), `docs/reglas_negocio.md`, `docs/solicitudes_cambio.md`, `docs/pendientes.md`, `docs/seguridad.md`, `docs/pruebas.md`, `Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md` (diccionario y diseño de la API; **parcialmente obsoleto**, ver dudas) y `docs/Examen_Final_Criterios_Evaluacion.pdf` (criterio C1: cada requisito con fuente en un documento, no en el código).

Qué se probará: el sistema es de **robos reportados** (la UI y la API dicen «accidentes»). Observable: **UI** = navegador; **API** = solo `curl`/Swagger (no hay pantalla).

## 1. Requisitos

Claves sin prefijos compartidos: `RN1`–`RN4`, `SC-001`…, `VAL-01`…`VAL-10`, `NF-01`…`NF-07` (con cero a la izquierda: nunca `VAL-1` junto a `VAL-10`). La columna «Documento» es la fuente; el código solo se cita en «Notas» cuando ningún documento fija el dato.

### 1.1 Reglas de negocio

| Clave | Descripción | Observable | Documento |
|---|---|---|---|
| RN1 | El borrado es lógico y exige motivo de 5 a 200 caracteres; el registro se conserva, deja de listarse y puede restaurarse. | UI + API | `docs/reglas_negocio.md`; plan (Eliminar) |
| RN2 | Toda escritura (crear, modificar, eliminar, restaurar) deja una fila en `historial_robo` con usuario, fecha y valores anterior y nuevo. | UI (historial) + API | `docs/reglas_negocio.md`; plan (Integridad y trazabilidad) |
| RN3 | Solo se editan los campos de la encuesta (fecha, tipo, colonia, forma de acción y, desde SC-001, requiere verificación); calle y datos personales se rechazan (422). | API | `docs/reglas_negocio.md`; plan (Privacidad en la captura) |
| RN4 | Un accidente eliminado no se modifica (409) y no se restaura si su colonia o tipo de robo están inactivos (409). | UI (aviso) + API | `docs/reglas_negocio.md`; `docs/solicitudes_cambio.md` (SC-002) |

### 1.2 Solicitudes de cambio visibles para el usuario

Observable «—» = no se ve ni se llama: es de despliegue, documentación o datos. No existen en ningún documento: **SC-003** y **SC-006** (el folio se saltó). **SC-013** no tiene sección en `solicitudes_cambio.md` (solo en `docs/seguridad.md` y en el código).

| Clave | Descripción | Observable | Documento |
|---|---|---|---|
| SC-001 | Marca «requiere verificación»: casilla en alta y modificación, indicador en lista y detalle, filtro y etiqueta en el historial. | UI + API | `docs/solicitudes_cambio.md` |
| SC-002 | Eliminado no se modifica; no se restaura con colonia o tipo inactivos. Se prueba bajo RN4. | UI + API | `docs/solicitudes_cambio.md`, `docs/reglas_negocio.md` |
| SC-003 | No existe (folio saltado). | — | ninguno |
| SC-004 | Activar un modelo solo con `POST /v1/modelos/activar`: `ADMIN_DATOS`, con motivo, registrado en `activacion_modelo`. Sin pantalla. | API | `docs/solicitudes_cambio.md` (SC-008 L7), `docs/pendientes.md` |
| SC-005 | Mapa, ranking y detalle muestran el riesgo del modelo activo con ficha del modelo (nombre, fecha de entrenamiento, datos hasta cuándo); sin modelo activo → 404 en español y aviso; estimado distinto de histórico; aviso de datos modificados tras entrenar. | UI + API | `docs/solicitudes_cambio.md`; plan (ética y uso responsable) |
| SC-006 | No existe (folio saltado). | — | ninguno |
| SC-007 | Saneamiento visible: «Cerrar sesión» revoca el token (UI + API); 5 fallos de login por minuto → 429 (UI + API); cambio de contraseña y «fecha futura» contra la fecha de México (solo API). | UI + API | `docs/solicitudes_cambio.md`, `docs/pendientes.md` (R10, R12–R14) |
| SC-008 | Importar CSV (`importar-csv`: hasta 1 MB, fila por fila, reporte de insertadas y rechazadas, mismo archivo dos veces → 409) y `pasos` en riesgo. Sin pantalla. | API | `docs/solicitudes_cambio.md`; plan (Crear por CSV) |
| SC-009 | Front: calendario semanal, mapa Leaflet con círculos por colonia, dashboard general y de colonia, insignia de entrenamiento. | UI | `docs/solicitudes_cambio.md`, `docs/pruebas.md` |
| SC-010 | Cierre v1.0 (CI, guía, reporte, plan v1.2). No cambia lo que ve el usuario. | — | `docs/solicitudes_cambio.md` |
| SC-011 | Panel derecho «Resumen del periodo» / «Detalle de la colonia» (esc o botón para volver), histórico de 30 días y calendario único Día/Semana; `GET /v1/incidencia/resumen`. Estado: pendiente de verificación visual. | UI + API | `docs/solicitudes_cambio.md` |
| SC-012 | Modelos de día que superan al baseline (versiones 87–91, **inactivas**). Solo se ve si `ADMIN_DATOS` las activa; hoy no es observable. | API (condicional) | `docs/solicitudes_cambio.md`, `docs/ml/` |
| SC-013 | Swagger, `/redoc` y `/openapi.json` solo con `ENTORNO=desarrollo`; `nosniff` y CORP en la API; ampliar 401/403. | API | `docs/seguridad.md` (H07, H19, §4). Sin sección en `solicitudes_cambio.md` |
| SC-014 | nginx: cabeceras (CSP, `X-Frame-Options`, `nosniff`…), sin versión, límite 20/s en `/api/` y 60/min en login (429 en JSON español). | API (`curl -I`) + UI (consola F12) | `docs/solicitudes_cambio.md` |
| SC-015 | Dependencias actualizadas y contenedores sin root. | — (`id`, `pip-audit`) | `docs/solicitudes_cambio.md` |
| SC-016 | La API corre como `rol_aplicacion` (sin DDL; historial y bitácora solo se anexan); `db` y `api` solo en 127.0.0.1. | API / infra | `docs/solicitudes_cambio.md` |

### 1.3 Validaciones del formulario de accidentes

La API valida siempre; el front añade `required`, `min` y `maxlength`. Mensaje esperado: en español, sin prefijo del campo y con mayúscula inicial (E2).

| Clave | Descripción | Observable | Documento |
|---|---|---|---|
| VAL-01 | Fecha, tipo de robo y colonia son obligatorios; tipo y colonia se eligen de listas, no se escriben. | UI + API | plan (Crear: «listas cerradas»); `Riesgo_Robos_Leon_Documentacion_A3_A4_A5.md` |
| VAL-02 | La fecha no puede ser futura: «No puede ser una fecha futura.»; se compara con la fecha de México. | UI + API | `CLAUDE.md`; `docs/pruebas.md` paso 5; `docs/pendientes.md` (E2, R10) |
| VAL-03 | La fecha no puede ser anterior a 2020-01-01 (el dataset empieza en enero 2020). | UI + API | A3/A4/A5 (Validación de entradas); el plan no la fija |
| VAL-04 | Forma de acción solo `CON_VIOLENCIA` o `SIN_VIOLENCIA`; sin ella o con otro valor, 422. | API | plan (Crear); A3/A4/A5 |
| VAL-05 | Colonia y tipo de robo deben existir y estar activos al crear (422). | API | A3/A4/A5; `docs/reglas_negocio.md` (notas RN4) |
| VAL-06 | Campos no permitidos (`calle`, `nombre_victima`, `origen`) → 422 «Campo no permitido: …». | API | plan (Privacidad en la captura); `docs/pendientes.md` (E7) |
| VAL-07 | Motivo de baja obligatorio de 5 a 200 caracteres: el modal bloquea con menos de 5. | UI + API | `docs/reglas_negocio.md` (RN1); `docs/pruebas.md` paso 7 |
| VAL-08 | `PATCH` sin campos, o con `null` en un campo obligatorio o en `requiere_verificacion`, → 422. | API | `docs/solicitudes_cambio.md` (SC-001: «no admite `null`») |
| VAL-09 | Importar CSV: fila por fila; fecha futura o tipo inexistente se rechazan sin detener el lote; `calle` se ignora; reporte de insertadas y rechazadas. | API | plan (Crear por CSV); `docs/solicitudes_cambio.md` (SC-008) |
| VAL-10 | Login: correo y contraseña obligatorios; contraseña nueva mínimo 8 caracteres y distinta de «dev-cambiar» en el seed. | UI (login) + API | `docs/pendientes.md` (R13). El máximo de 128 solo está en el código |

### 1.4 Requisitos no funcionales

| Clave | Descripción | Observable | Documento |
|---|---|---|---|
| NF-01 | Disponibilidad: con la API caída, la UI muestra error con «Reintentar» en unos 3 s (504 de nginx) y se recupera al volver la API. | UI | `docs/pendientes.md` (E1), `docs/pruebas.md` paso 11 |
| NF-02 | Mensajes de error en español, sin trazas ni cadenas de conexión (401, 403, 404, 409, 422, 429). Con la BD caída: sin probar (H20). | UI + API | `CLAUDE.md`; A3/A4/A5 («No exponer de más»); `docs/seguridad.md` (H20) |
| NF-03 | Control de acceso: sin token → 401; rol insuficiente → 403; MANDO consulta; ANALISTA crea, modifica y ve historial; ADMIN_DATOS elimina, restaura y ve eliminados; botones ocultos según rol. | UI + API | plan (tabla de permisos); `docs/pendientes.md` (R1); `docs/seguridad.md` |
| NF-04 | Sesión y límite de login: JWT de 30 min; cerrar sesión lo revoca; 5 fallos por minuto → 429 «Demasiados intentos…». | UI + API | `docs/pendientes.md` (R12–R14); A3/A4/A5 |
| NF-05 | Privacidad: ninguna pantalla ni respuesta muestra calle ni datos personales; el texto de la API se escapa en el HTML. | UI + API | plan (Privacidad desde el diseño); `CLAUDE.md`; `docs/seguridad.md` (H15 por confirmar) |
| NF-06 | Seguridad de despliegue: cabeceras CSP, `X-Frame-Options`, `nosniff`; versión de nginx oculta; Swagger apagado en producción. | API (`curl -I`) | `docs/seguridad.md` (H03, H04, H07), `docs/solicitudes_cambio.md` (SC-014) |
| NF-07 | Transparencia del modelo: toda pantalla de riesgo indica modelo, fecha de entrenamiento y datos hasta cuándo; índice 0–100 como prioridad relativa, no probabilidad; aviso de subregistro; niveles Bajo <30, Moderado 30–55, Alto 56–70, Muy alto >70. | UI | `CLAUDE.md`; `README.md`; plan (ética) |

## 2. Datos de prueba disponibles

Fuente: `api/app/seed.py`. La contraseña de los tres usuarios es la variable `SEED_PASSWORD` (obligatoria, mínimo 8 caracteres); **no se copia aquí** ni en ningún archivo del repo. Pídela al dueño del entorno que se prueba.

### 2.1 `python -m app.seed` (ficticio, sin calle; idempotente)

| Dato | Contenido |
|---|---|
| Roles | `MANDO` (solo consulta), `ANALISTA` (consulta, crea, modifica, historial), `ADMIN_DATOS` (además elimina, restaura, ve eliminados) |
| Usuarios | `mando@ejemplo.mx` (MANDO), `analista@ejemplo.mx` (ANALISTA), `admin@ejemplo.mx` (ADMIN_DATOS) |
| Tipos de robo (7) | `CASA_HABITACION`, `MOTOCICLETA`, `NEGOCIO`, `TRANSEUNTE`, `AUTOPARTES`, `VEHICULO`, `DIVERSOS` |
| Colonias (12, coordenadas aproximadas, todas activas) | Centro Histórico, San Miguel, El Coecillo, Las Joyas, 10 de Mayo, León I, Campestre, Piletas, San Juan Bosco, Jardines de Jerez, Valle de Señora, San Jerónimo |
| Robos (12) | De 2021 a 2024 (el último, 30 oct 2024), origen `FISCALIA`, un lote (`muestra_fiscalia_ejemplo.csv`), mezcla `CON_VIOLENCIA`/`SIN_VIOLENCIA`; ninguno eliminado ni con `requiere_verificacion` |
| `seed --usuarios` | Solo roles y usuarios (lo usa el arranque de la entrega 2P junto con `app.cargar_demo`; las 12 colonias ficticias no se crean) |

El seed **no** trae: accidentes eliminados, colonias o tipos inactivos, versiones de modelo, predicciones ni historial. Cada prueba debe crearlos (como `prueba_api.sh`: colonia nueva que luego se desactiva; accidentes que se eliminan). Sin predicciones ni modelo activo, SC-005 y NF-07 solo se ven en la base de prueba o en la de la entrega.

### 2.2 Otros conjuntos (según el entorno)

| Conjunto | Qué trae | Cómo se obtiene |
|---|---|---|
| Entrega 2P / nube | ~56 mil robos reales sin calle, 1 118 colonias y predicciones del modelo activo | `db/datos_demo/*.csv.gz`, los carga `app.cargar_demo` si `robo_reportado` está vacía |
| Datos de la Fiscalía (ETL) | ~56 mil robos ene 2020–ago 2026 | `datos/*.csv` (no viajan en git) + `python -m app.etl.cargar` |
| Base `riesgo_robos_test` | Seed + predicciones sintéticas (`scripts/datos_prueba_riesgo.sql`); web de prueba en :8081 | `scripts/prueba_riesgo.sh` (perfil `test`) |
| Modelos en la base real | Versiones 34 (`DIA`) y 35 (`SEMANA`), `BASELINE_PROMEDIO`, activas; versiones 87–91 inactivas | Estado documentado al 2026-11-02/04; **no verificado hoy** (el MCP `postgres` no conectó) |
| Residuos de pruebas anteriores | 4 accidentes de prueba vigentes y decenas eliminados en la base real | `docs/pendientes.md` §4 |

## 3. Cobertura automatizada actual

La carpeta de pruebas de la API es `api/app/tests/`. Cifras no verificadas hoy: `docs/solicitudes_cambio.md` dio 27 pruebas de API y 349 del pipeline el 2026-11-24, antes de agregar `test_seguridad.py` (SC-013), que aún no está confirmado en verde.

### 3.1 `pytest` de la API (base `_test`)

| Archivo | Qué prueba | Claves |
|---|---|---|
| `test_accidentes.py` | 401 sin token; MANDO consulta pero no crea (403); fecha futura 422; salida sin calle ni datos personales; eliminar exige rol y motivo (403, 422); borrado lógico, segundo borrado 409, restaurar e historial (CREAR/ELIMINAR/RESTAURAR); modificar guarda anterior y nuevo; importar CSV (insertadas y rechazadas, `calle` ignorada, repetir 409); MANDO sin acceso a lotes y modelos | RN1, RN2, VAL-02, VAL-07, VAL-09, SC-008, NF-03, NF-05 |
| `test_seguridad.py` (nuevo, sin versionar) | 401 en 14 rutas; token mal formado 401; 403 por rol en 8 casos (incluye activar modelo con ANALISTA); `nosniff` y CORP; sin `/docs`, `/redoc` ni `/openapi.json` fuera de desarrollo | NF-03, NF-06, SC-013, SC-004 (solo el 403) |
| `test_fecha.py` | «Fecha futura» contra la fecha de México con reloj fijo | VAL-02, SC-007 |
| `test_resumen_incidencia.py` | `GET /v1/incidencia/resumen`: 401, ciudad, colonia, errores, ventana `hasta` | SC-011 |
| `test_rol_aplicacion.py` | La API corre como `rol_aplicacion`; `DROP`/`CREATE`/`ALTER`/`TRUNCATE` fallan; historial y bitácora no se actualizan ni borran | SC-016, NF-06 |

### 3.2 Scripts de `curl` (no `pytest`)

| Script | Cobertura relevante |
|---|---|
| `scripts/prueba_api.sh` (344 líneas; stack real y `SEED_PASSWORD`) | 401 sin token en todas las rutas, token mal formado, vencido y firmado con otra clave; 403/200 por rol; alta con calle, dato personal, fecha futura, forma fuera de catálogo, colonia inexistente e inactiva, tipo inexistente y sin forma (VAL-01, 02, 04, 05, 06); `PATCH` vacío y con `null` (VAL-08); ciclo de vida; RN4 con colonia inactiva; historial de 5 filas (RN2); SC-001 completo; cambio de contraseña; logout revoca; 429 de login con bitácora (NF-04); el seed exige `SEED_PASSWORD` |
| `scripts/prueba_riesgo.sh` | Endpoints de riesgo con predicciones sintéticas (SC-005, SC-008, SC-011, `pasos`, activar modelo) |
| `scripts/prueba_front.sh` | Humo del front: assets locales, marcadores del HTML, endpoints que usa. **No abre navegador.** |
| `scripts/prueba_arranque.sh` | Arranque y `healthcheck` (R9) |
| `scripts/ci.sh` | Corre todo lo anterior más `pytest` de la API y del pipeline en un stack aislado |

### 3.3 Huecos (sin cobertura automatizada)

- **Todo lo que solo se ve en el navegador:** casilla y filtro de SC-001, modal de motivo (VAL-07), aviso de RN4, «Reintentar» (NF-01), ficha del modelo y avisos (SC-005, NF-07), botones ocultos por rol, panel de SC-011, mensaje de 429 en pantalla. Solo existe el recorrido manual de `docs/pruebas.md` (anterior a la autenticación y a SC-009/011). No hay herramienta de navegador automatizada ni carpeta `e2e/`.
- VAL-03 (fecha < 2020-01-01), VAL-10 (contraseña corta) y RN3 completo (campos no editables en `PATCH`): sin prueba nombrada (confirmar con `grep`).
- RN4 por tipo de robo inactivo: sin prueba (no hay endpoint de baja de tipo).
- SC-004: `POST /v1/modelos/activar` con `ADMIN_DATOS` y motivo no está en `pytest`; depende de `prueba_riesgo.sh`.
- NF-02 con la BD caída (H20) y H15 (atributo HTML controlable): sin probar. NF-06: cabeceras comprobadas con `curl` y ZAP, no con `pytest` (salvo `nosniff`/CORP de la API); F12 con sesión pendiente (SC-014).

## 4. Dudas y contradicciones entre documentos

**Decisiones que hay que tomar antes de probar**
1. **Swagger en la nube.** `docs/seguridad.md` y el código (SC-013) apagan `/docs` y `/openapi.json` con `ENTORNO=produccion`, y `docker-compose.azure.yml` lo fija así. El examen (A3, carpeta `04_API/openapi.json`) pide una URL pública de la documentación de la API, y `CLAUDE.md` presenta Swagger completo como entregable de la 2P. ¿Se prueba SC-013 (404) o se publica la documentación? No se pueden cumplir las dos en el mismo despliegue.
2. **Qué entorno se prueba:** local (`localhost:8080`, `ENTORNO=desarrollo`) o nube (Azure, sin `/docs`). Cambia los resultados esperados de NF-06, NF-04 (límite de nginx) y NF-01 (no se puede detener la API en la nube).
3. **Zona horaria (R10):** el front limita la fecha con la hora del navegador y la API con UTC-6 fijo. Cerca de la medianoche local, VAL-02 puede dar resultados distintos en UI y API.

**Contradicciones entre documentos**
4. **SC-013** está implementada (`main.py`, `test_seguridad.py`, ambos sin versionar) pero `docs/solicitudes_cambio.md` no la lista ni tiene sección, y `docs/seguridad.md` la marca pendiente. Tampoco están en la tabla de `solicitudes_cambio.md` SC-011, SC-014, SC-015 y SC-016, aunque sus secciones existen.
5. **SC-004:** la tabla dice «Implementada en SC-008 L7», pero su sección sigue «Registrada» y describe `pipeline.activar`, que ya no existe. `README.md` también enseña `pipeline.activar` y dice que activar no tiene autenticación.
6. **SC-005** dice «en la base real no hay modelo activo todavía»; `CLAUDE.md` y `pendientes.md` dicen que 34 y 35 están activas. `docs/pruebas.md` aún describe el ranking como simulado en el paso 1.
7. **SC-009** incluye el panel «Comparar modelos»; SC-011 y `CLAUDE.md` lo retiran del front. `docs/pruebas.md` no se ha actualizado.
8. **A3/A4/A5 obsoleto** (ya lo avisa `CLAUDE.md`): `POST /accidentes/importaciones` multipart de 5 MB (real: `importar-csv`, `text/csv`, 1 MB), `PUT /accidentes/{id}` (no existe), `?motivo=` en query (real: cuerpo), argon2/bcrypt (real: scrypt), límite de 30 escrituras/min por usuario (no implementado), `horizonte` en vez de `granularidad`. Se usa como fuente solo donde no contradice a `solicitudes_cambio.md`.
9. **Plan:** `planProyecto_v1.1.docx` dice React + TypeScript; `planProyecto.docx` (v1.2) dice HTML estático. El plan habla de «Responsable de datos» y A3/A4/A5 de `ADMIN_DATOS`: mismo rol. El plan y `reglas_negocio.md` difieren en RN3 (4 campos frente a 5 con SC-001; el plan no se actualizó).
10. **Cifras:** `CLAUDE.md` da 14 pruebas de API y 337 del pipeline; `solicitudes_cambio.md`, 27 y 349 (2026-11-24), y desde entonces se añadió `test_seguridad.py`.
11. **Variables obligatorias:** `README.md` y `CLAUDE.md` piden tres (`POSTGRES_PASSWORD`, `JWT_SECRET`, `PIPELINE_ML_PASSWORD`); desde SC-016 también `APP_DB_PASSWORD`.
12. **Bitácora:** `seguridad.md` dice que solo cubre el login; `solicitudes_cambio.md` (SC-008 L7) dice que activar modelos también escribe en ella; A3/A4/A5 dice que registra «cada petición relevante».
13. **`pendientes.md`:** R7 y R3 figuran resueltos en la tabla pero abiertos en la lista de pendientes; R13 cita una contraseña por defecto en el seed que ya no existe; R9 aparece resuelto y con causa sin confirmar a la vez.
14. **Límite de login:** la API corta a 5 fallos/min; nginx deja 60/min en login. La prueba de 429 asume que corta primero el de la API.

**Dudas abiertas**
15. VAL-03 (< 2020-01-01) solo está en A3/A4/A5, no en el plan ni en `reglas_negocio.md`: ¿regla de negocio o límite del dataset?
16. VAL-10: el mínimo de 8 caracteres está en `pendientes.md`; el máximo de 128 solo en el código. ¿Se prueba?
17. SC-012: las versiones de día 87–91 siguen inactivas. ¿Se activan antes de probar (entonces el ranking cambia de modelo) o se prueba con el baseline?
18. H13 (¿`.env.example` contiene un valor real?) y H15 (atributo HTML controlable, ZAP 10031) siguen «por confirmar»; afectan NF-05 y la seguridad de despliegue. No leí `.env` ni `.env.example` (acceso denegado).
19. Las contraseñas cambiadas con `POST /auth/cambiar-password` no se restauran solas: si `prueba_api.sh` falla a medias, la base queda con otra clave.
20. El estado real de la base (versiones activas, colonias activas, residuos de prueba) es de principios de noviembre; hay que consultarlo antes de fijar datos de entrada exactos.

## 5. Dudas resueltas (actualizado 2026-12-02)

| Duda | Resolución | Dónde queda |
|---|---|---|
| 1. Swagger en la nube | Público en Azure (`ENTORNO=desarrollo`) porque el examen pide la URL de documentación; sigue cerrado por defecto | `solicitudes_cambio.md` (SC-013); CP-28 |
| 2. Entorno que se prueba | Los dos: local para todo y nube para lo que no altera el servicio (CP-23 no se ejecuta en la nube) | columnas «en la nube» de la matriz |
| 4. SC-013 sin sección | Registrada en `docs/solicitudes_cambio.md` con su decisión | `solicitudes_cambio.md` |
| 17. SC-012 (versiones 87–91) | Se prueba con el baseline y no se activa ningún modelo | CP-27 |
| 18. H13 y H15 | H13: valor rotado y `SEED_PASSWORD` vaciado en `.env.example`; H15: falso positivo (radio estático de `accidentes.html`, sin reflejo) | `seguridad.md` |
| H20 (BD caída) | Comprobado: 500 genérico sin traza; `/health` 503 | `docs/evidencias/despues/h20-bd-detenida.txt` |
| Cobertura de CP-25 (sin modelo activo) | La parte API se repitió con `scripts/prueba_riesgo.sh`; la parte UI (aviso en el dashboard) sigue sin probarse | `docs/evidencias/CP-25_prueba_riesgo.txt` |

Siguen abiertas, sin afectar la matriz: 3 (zona horaria, R10), 5 a 16, 19 y 20.
