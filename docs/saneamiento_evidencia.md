# SC-007 · Evidencia de saneamiento

Una sección por capa: comando, resultado **antes** (pruebas en rojo), resultado **después** (verde, contra el stack real) y commit.

Fecha de inicio: 2026-11-03 · Rama: `feat/sc-007-saneamiento` (desde `feat/sc-005-riesgo-real`).

## Capa 1 · Arranque (R9)

**Causa confirmada (antes era «sin confirmar»):** `docker compose up -d --build web` también reconstruye las dependencias (`api`) y Compose 5.0.1 **recrea** el contenedor `api` aunque la imagen y el hash de configuración no cambien (`docker events`: `api create/kill/stop/die/destroy/rename/start`). `up -d --force-recreate web` (sin `--build`) y `up -d --build --no-deps web` dejan `api` intacta.

**Prueba:** `scripts/prueba_arranque.sh` (nueva). Mide si `api` se reinicia y cuántos segundos `/api/health` no da 200.

| Comando | Antes (rojo) | Después (verde) |
|---|---|---|
| `up -d --build web` | `FALLA api se reinició`; `/api/health` sin 200 durante 3 s (2 corridas) | `FALLA api se reinició` (sigue), pero `/api/health` sin 200 durante 1 s por el `healthcheck` |
| `up -d --build --no-deps web` | — | `ok api no se reinició`; sin 200 durante 1 s |

**Cambios:** `healthcheck` en `api` (`/health`, `start_period` 20 s por `alembic upgrade head`); `web` con `depends_on: api: service_healthy`; el comando documentado en `CLAUDE.md` pasa a `--no-deps`.

**Límite:** Compose sigue recreando `api` si se omite `--no-deps`; se resuelve por convención documentada, no por configuración.

## Capa 2 · Seguridad de la API (R10, R12, R13, R14)

**Sin migración nueva.** `bitacora_auditoria` ya existía desde la `0001` (modelo `BitacoraAuditoria`, sin uso). R12 y R14 se apoyan en ella: no hubo tabla ni columna nuevas. Su `id_usuario` es opcional, así que un correo inexistente cuenta solo por IP y no se guarda el correo escrito.

**Pruebas en rojo** (salida de `scripts/prueba_api.sh` antes de tocar la API, 22 fallos; las 189 comprobaciones previas pasaban):

| Riesgo | Caso | Resultado antes |
|---|---|---|
| R10 | `python -m unittest app.tests.test_fecha` (reloj fijo 20:00 locales = 02:00 UTC) | `ImportError` (no existía `hoy_mx`) |
| R13 | el seed con `SEED_PASSWORD` vacía, `corta` y `dev-cambiar` | los tres **aceptados** |
| R13 | `POST /auth/cambiar-password` | 404 (no existía); la contraseña vieja seguía sirviendo |
| R14 | `POST /auth/logout` y reuso del token cerrado | 404 y `GET /auth/me` con el token cerrado → **200** |
| R12 | 12 logins fallidos seguidos | `12 x 401, 0 x 429`; el login correcto después → 200; `bitacora_auditoria` con 0 filas |

**Cambios:** `hoy_mx()` con UTC-6 fijo (comentario: México abolió el horario de verano en 2022; sin `tzdata`); límite de 5 fallos por minuto por IP o por usuario con 429 (los 429 no se registran, para no alargar el bloqueo); `LOGIN`, `LOGIN_FALLIDO`, `LOGOUT`, `CAMBIO_PASSWORD` y `CAMBIO_PASSWORD_FALLIDO` en la bitácora; `POST /auth/logout` y `/auth/cambiar-password`; el token lleva `emi` (instante con fracción) y `usuario_actual` lo compara con el último `LOGOUT` o `CAMBIO_PASSWORD` del usuario; seed sin valor por defecto; `auth.js` llama a `/auth/logout` antes de volver al login.

**Después (verde, contra el stack real):**
- `scripts/prueba_api.sh`: **211 comprobaciones ok, `TODO OK`** (134 de la capa de autenticación original + catálogos + las nuevas).
- `unittest app.tests.test_fecha`: 4 pruebas ok.
- `SEED_PASSWORD=… scripts/prueba_riesgo.sh` (base de prueba): 173 ok, `TODO OK`.
- Front servido con `Api.logout` (`curl localhost:8080/js/auth.js`). No se recorrió en el navegador.

**Límites declarados:**
- La IP sale de `X-Real-IP` (nginx); con `:8000` publicado un cliente directo puede falsearla. El límite por usuario sigue valiendo. En producción no se publica ese puerto.
- El límite por usuario permite bloquear una cuenta ajena durante un minuto con intentos fallidos (a cambio de frenar la fuerza bruta).
- La consulta de revocación va por petición sin índice (bitácora pequeña); con volumen, índice `(id_usuario, accion)` en una migración.
- R14: el token sigue en `sessionStorage`; la cookie `HttpOnly` con CSRF queda fuera del SC-007.
- R12 en `prueba_api.sh`: el límite cuenta por IP y todas las pruebas comparten la de nginx, así que la sección va al final y espera 62 s; no se debe agregar antes un caso con 5 o más fallos.
- Las bitácora de escrituras (`POST/PATCH/DELETE` de accidentes) no se agregó; ya existe `historial_robo`.
- **Incidente de la prueba:** corridas intermedias dejaron la contraseña de `analista@ejemplo.mx` cambiada a un valor aleatorio; se restauró con `hash_password('dev-cambiar')` de la propia app y la prueba ahora se recupera sola (contraseña fija de prueba).
- Los usuarios que ya existían en la base conservan su hash; el seed no los toca. Rotar con `cambiar-password`.

## Capa 3 · Pruebas del pipeline aisladas de la base real (R15)

**Antes (rojo, 2026-11-03):** `docker compose run --rm pipeline python -m pytest -q` → `3 failed, 184 passed in 130.63s`. Las 3 de `tests/test_activar.py` (`assert [34, 35] == []`): las pruebas se conectaban a la base real, donde están activas las versiones 34 y 35. Además `tests/test_aislamiento.py` (nuevo) no podía ni cargarse: `ModuleNotFoundError: No module named 'tests.conftest'`.

**Cambios:**
- `pipeline/tests/conftest.py`: fixture autouse que reemplaza `config.DATABASE_URL` por `TEST_DATABASE_URL`; `validar_url_de_prueba` lanza `RuntimeError` si la base no termina en `_test`. Así hasta el código que llama a `crear_engine()` va a la base de prueba.
- `docker-compose.yml`: `TEST_DATABASE_URL` en `pipeline` (rol `pipeline_ml`, base `riesgo_robos_test`).
- `test_activar.py`: la transacción parte con `UPDATE version_modelo SET es_activa = false` (se deshace al final); no depende de qué haya activo.
- `test_predecir.py`: el test de punta a punta usaba 30 colonias de la base real; ahora usa las que tenga la base de prueba. Al migrarlo apareció que con menos de 20 colonias `recall_at_k` pasa de 1 y rompe `ck_version_modelo_recall` (K=20 y 50), así que `scripts/datos_prueba_riesgo.sql` suma 40 colonias de relleno con un robo cada una (fecha 2020-01-02, sin predicciones).

**Después (verde):** `pytest -q` → `194 passed` (187 previas + 7 de aislamiento), 0 fallas. `scripts/prueba_riesgo.sh` con el relleno: 173 ok, `TODO OK`. Las versiones 34 y 35 siguen activas en la base real.

**Límites:** hay que correr `scripts/prueba_riesgo.sh` antes de `pytest` (crea y prepara `riesgo_robos_test`); sin esa base los tests con BD fallan con error de conexión. Ese script recrea la base y borra lo que hubiera.

## Capa 4 · Reproducibilidad del pipeline (R16, R17, R19)

**Decisiones del cliente aplicadas:** el hash viejo se acepta al reutilizar las versiones 34 y 35 y el candado de «la prueba se mide una vez» usa la **versión** como llave, no el hash.

**Antes (rojo):** `tests/test_reproducibilidad.py` (12 pruebas nuevas) no se podía cargar: `ImportError: cannot import name 'hash_panel_v1'`. También se cambió la aserción de nombres de artefacto de `test_predecir.py` (usaba `ruta_artefacto`, que no existía).

**Cambios:**
- **R16:** `hash_panel` ignora `etiqueta` e incluye los nombres de columna; `hash_panel_v1` conserva la fórmula anterior; `HASH_ALGORITMO = 2` se guarda en `version_modelo.hiperparametros.hash_algoritmo`. `ejecutar` busca la versión con el hash nuevo y, si no existe, con el anterior; si la encuentra la reutiliza y no mide la prueba.
- **R17:** `ejecutar(..., decidido=)`: antes de medir la prueba compara el modelo y los parámetros con `oficial_<g>.json` y lanza `ValueError` si difieren (otro modelo, o el mismo con otros parámetros). `main` lee siempre `oficial_<g>.json`; sin él, `predecir` termina con «Falta artefactos/oficial_<g>.json». La llave de reuso sigue siendo `(nombre_algoritmo, version)`; reutilizar una versión ya medida no pasa por la guarda.
- **R19:** `modelos.ruta_artefacto` nombra el `.joblib` con el hash del dataset y el de los parámetros (lo usan `predecir` y `modelos.correr`, que antes sobrescribía `<g>_<mejor>.joblib`); `oficial_<g>.json` guarda `hash_dataset` y `semilla`; `predecir.verificar_oficial` aborta si el hash difiere y avisa si el archivo es anterior (sin hash); `reporte` (baseline), `diagnostico` y `evaluar` imprimen la semilla.

**Después (verde):** `docker compose run --rm pipeline python -m pytest -q` → `206 passed` (194 + 12), contra `riesgo_robos_test`.

**Comprobación con datos reales (solo lectura, rol `pipeline_ml`):** con los datos de hoy, `hash_panel_v1` del panel etiquetado reproduce `version_dataset` de las versiones activas (día `6f9efdd3f42a…`, semana `9dc87a36ba36…`) y el identificador recalculado coincide con la versión guardada (`dia-3c1aeb46b9be` y `semana-cb03d89c11cf`; modelos `MEDIA_MOVIL` y `MEDIA_MOVIL_8`). Por tanto `predecir` reconocerá la 34 y la 35 y no volverá a medir la prueba. El hash nuevo con y sin etiqueta coincide (día `6a6e28af…`, semana `79f3db08…`).

**Límites:**
- No se corrió `pipeline.predecir` contra la base real (escribe en `version_modelo`); la reutilización se probó con la prueba sintética y con el cálculo de identificadores sobre datos reales.
- Los `oficial_<g>.json` ya existentes no traen hash: `predecir` imprime el aviso hasta que se vuelva a correr `pipeline.modelos`.
- Las versiones 34 y 35 conservan `hash_dataset` del algoritmo 1 en `hiperparametros` (sin `hash_algoritmo`); no se modificaron.
- Los reportes de `docs/ml/` no se regeneraron: llevarán la semilla en la próxima corrida.

## Capa 5 · Seguridad del pipeline (R20, parte de seguridad)

**Antes (rojo):** `tests/test_permisos.py` (nuevo): 5 fallas. `pipeline_ml` pudo hacer `UPDATE version_modelo SET recall_at_k = 0.99`, `metricas_prueba` y `supera_baseline` (sin `permission denied`), y `registrar_version` aceptó llaves que no eran columnas (el intento de inyección `recall_at_k) VALUES (1); DROP TABLE version_modelo; --` llegó a la base y falló allí como error de SQL, no como rechazo previo).

**Cambios:**
- `registrar_version` valida las llaves de `fila` contra `COLUMNAS_VERSION` (lista fija de las 17 columnas que escribe) y lanza `ValueError("columnas no permitidas…")` antes de armar el SQL.
- Migración `0007` (la `0007` quedó libre: la bitácora no necesitó migración): `REVOKE UPDATE ON version_modelo FROM pipeline_ml` y `GRANT UPDATE (es_activa)`. El rol sigue insertando versiones y activando una; ya no puede cambiar lo que una versión midió. `prediccion_riesgo` no cambia (el upsert de corridas repetidas necesita `UPDATE`).
- El test de reutilización con hash viejo ya no hace `UPDATE version_modelo SET version`: simula las versiones antiguas parchando `hash_panel`.

**Después (verde):**
- Migración aplicada con Alembic a la base real y a la de prueba. Base real: `has_table_privilege(pipeline_ml, version_modelo, UPDATE)` = f, `UPDATE (es_activa)` = t, `UPDATE (recall_at_k)` = f. `downgrade` a `0006` devuelve el `UPDATE` completo y `upgrade` lo vuelve a acotar (probado en la base de prueba).
- `scripts/prueba_riesgo.sh` (recrea la base de prueba desde cero con toda la cadena de migraciones): 173 ok, `TODO OK`.
- `pytest -q`: `212 passed` (206 + 6), incluidos `test_activar.py` (activar sigue funcionando con el `UPDATE` acotado).

**Límites:** no se ejecutó `pipeline.activar` contra la base real (cambiaría datos); su `UPDATE` de `es_activa` quedó cubierto por las pruebas contra la base de prueba y por la consulta de privilegios. El resto de R20 (texto fijo en `seccion_final`, F1 de validación optimista, frame completo en `evaluar`, `config` sin validar la disyunción de ventanas) no es de seguridad y queda fuera del SC-007.
