# Seguridad — Riesgo Robos en León

Revisión de seguridad según la guía del Tema 9 (Ing. Ricardo Medrano). Línea base tomada el **2026-11-24** sobre la rama `feat/entrega-2p`, con el stack local (`web` :8080, `api` :8000, `db` :5433). Evidencia cruda en [`docs/evidencias/antes/`](evidencias/antes/); la de después irá en `docs/evidencias/despues/`.

Estado: **Fase 0 (línea base) y Fase 1 (matriz) hechas. Fase 2 en curso: SC-015, SC-014 y SC-016 implementadas y verificadas (2026-11-24, stack aislado de `ci.sh`); SC-013 implementada (registrada en `solicitudes_cambio.md`); H13, H15 y H20 resueltos.** SC-013 a SC-016 desplegadas en Azure (comprobado 2026-12-02: cabeceras SC-014 y API con `rol_aplicacion`).

Alcance: solo la aplicación propia. No se usó el escaneo activo de ZAP. ZAP contra Azure aún no se corre (falta la URL pública).

## 1. Qué se corrió

| Herramienta | Comando / archivo de evidencia |
|---|---|
| Gitleaks (archivos e historial) | `gitleaks-dir.txt/.json`, `gitleaks-git.txt/.json` (redactado) |
| Bandit + pip-audit (dentro de `api`) | `bandit-pipaudit.txt` |
| Semgrep CE `p/python` | `semgrep.txt` |
| Trivy `fs` (vuln, secret, misconfig) | `trivy.txt` |
| ZAP baseline del front (:8080) | `zap-base-antes.html/.txt` |
| ZAP API con `/openapi.json` (:8000) | `zap-api-antes.html/.txt` |
| Revisión manual con `curl` | `revision-manual.md` |

## 2. Revisión manual

| Pregunta | Respuesta (2026-11-24) |
|---|---|
| ¿Alguien sin sesión puede leer, crear, modificar o borrar? | **No.** GET/POST/DELETE sobre `/accidentes`, `/riesgo/ranking`, `/colonias` y `:8000/v1/accidentes` dan **401**. Solo `/health` es público. |
| ¿Qué dato debe salir de la sesión? | `historial_robo` y `bitacora_auditoria` ya guardan al usuario que actuó; el rol se lee de la BD en cada petición. Sin hallazgo. |
| ¿Qué responde la API si falla la BD? | **Por probar:** detener `db` y revisar que la respuesta no filtre trazas ni cadenas de conexión (H20). |
| ¿Servicio de IA con texto del usuario (OWASP LLM)? | **No aplica.** No hay LLM. El ML corre por lotes sobre `v_accidentes_activos`, sin texto libre del usuario. La única entrada no confiable es el CSV de `importar-csv` (H17). |
| ¿Swagger y OpenAPI expuestos? | **Sí.** `:8000/docs` y `/openapi.json` responden 200 sin sesión (H07). |
| ¿Procesos sin root? | **No.** `api` y `web` corren como `uid=0` (H06). |
| ¿Usuario de BD de la API? | `riesgo`, el dueño de la base (H08). |

### STRIDE sobre Front → nginx → API → PostgreSQL (borrador a validar)

| Letra | Pregunta | Estado |
|---|---|---|
| **S**poofing | ¿Alguien puede hacerse pasar por otro usuario? | JWT HS256 de 30 min, contraseñas con scrypt, 5 fallos/min → 429. Riesgo: la IP del límite sale de `X-Real-IP` y `:8000` está publicado (H09); PyJWT con CVE crítica (H01). |
| **T**ampering | ¿Se pueden alterar datos sin rastro? | Borrado lógico con motivo e historial de valores anteriores y nuevos. Sin hallazgo. |
| **R**epudiation | ¿Se puede negar una acción? | `bitacora_auditoria` solo cubre el login; las escrituras quedan en `historial_robo`. Pendiente conocido de A5. |
| **I**nformation disclosure | ¿Se filtra información? | Sin calle ni datos personales; todo da 401. Fugas: versión de nginx (H04), Swagger abierto (H07). |
| **D**enial of service | ¿Se puede saturar? | Solo hay límite en el login; nginx sin `limit_req` (H05). |
| **E**levation of privilege | ¿Se puede subir de rol? | Rol leído de la BD en cada petición; hay pruebas de 403. Riesgo: la API corre como dueño de la BD (H08). |

## 3. Matriz de hallazgos

Categorías OWASP Top 10:2025. Riesgo: Alto = explotable sin credenciales y con daño directo; Medio = requiere condiciones o el daño es limitado; Bajo = informativo o defensa en profundidad.

| ID | Hallazgo | OWASP 2025 | Cómo se detectó | Riesgo | Decisión | Corrección |
|---|---|---|---|---|---|---|
| H01 | PyJWT 2.10.1 con 22 avisos, incluido `CVE-2026-102268` (crítico: evasión de autenticación) y `CVE-2026-102267` (alto). Es la librería del login. | A03, A07 | pip-audit; Trivy | Alto | Corregir. **Hecho:** PyJWT 2.15.1 (pip-audit 0) | SC-015 |
| H02 | `starlette` 0.41.3 (14 avisos, vía FastAPI) y `pytest` 8.3.4 (2 avisos) desactualizados. | A03 | pip-audit; Trivy | Medio | Corregir. **Hecho:** FastAPI 0.165.0 / Starlette 1.10.0, pytest 9.2.0 | SC-015 |
| H03 | nginx sin CSP, `X-Frame-Options`, `X-Content-Type-Options`, `Permissions-Policy`, `Referrer-Policy`, HSTS ni COEP/CORP. | A02 | ZAP baseline (10020, 10021, 10038, 10063, 90004); `curl -I` | Medio | Corregir. **Hecho** (CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, COOP, CORP, HSTS). Quedan aceptados `style-src 'unsafe-inline'` y COEP: ver H23. | SC-014 |
| H04 | nginx publica su versión (`Server: nginx/1.31.7`); ZAP la marca con vulnerabilidades conocidas. | A02, A03 | ZAP 10036, 10009, 20020; `curl -I` | Medio | Corregir (`server_tokens off` en SC-014; imagen fijada `nginx-unprivileged:1.31-alpine` **hecha** en SC-015; `server_tokens off` **hecho** en SC-014) | SC-014, SC-015 |
| H05 | Sin límite de peticiones en nginx; solo el login tiene límite, dentro de la API. | A06, A07 | Revisión de `nginx.conf` | Medio | Corregir: **hecho** (`limit_req` 20/s en `/api/`, 60/min en login, 429 en JSON) | SC-014 |
| H06 | `api`, `web` (y `pipeline`) corren como root. Sin `USER` ni `HEALTHCHECK` en los Dockerfile. | A02 | Trivy DS-0002, DS-0026; `id` en los contenedores | Medio | Corregir `USER`: **hecho** (api uid 10001, web nginx 101, pipeline 10001). `HEALTHCHECK`: Falso positivo, `api` ya lo declara en `docker-compose.yml`. | SC-015 |
| H07 | Swagger (`/docs`) y `/openapi.json` abiertos sin sesión. | A02 | `curl` → 200; ZAP API | Medio | Corregir (solo en desarrollo, por variable de entorno) | SC-013 |
| H08 | La API se conecta con `riesgo`, dueño de la BD: puede crear y borrar tablas si hay una inyección. | A01, A02 | Revisión de `DATABASE_URL` | Medio | Corregir: **hecho** (migración `0011_rol_aplicacion`, sin DDL; bitácora e historial solo se anexan) | SC-016 |
| H09 | `:8000` y `:5433` publicados en `docker-compose.yml`. Con `:8000` accesible, el cliente puede fijar `X-Real-IP` y evadir el límite de login (R12). | A02, A07 | `docker compose ps`; revisión | Medio | Corregir en compose (no publicar `db`, `api` solo para desarrollo). **Hecho:** `db`, `api` y las de prueba solo en `127.0.0.1`. En Azure `docker-compose.azure.yml` ya publica solo `web`. | SC-016 |
| H10 | Imagen de producción con `--reload` (compose) y con `pytest` y `httpx` en `requirements.txt`. | A02 | Revisión de `Dockerfile`, compose y `requirements.txt` | Bajo | Corregir: **hecho** (`requirements-dev.txt` y build arg `DEV`). `--reload` solo está en el compose de desarrollo; Azure y el `CMD` de la imagen no lo usan. | SC-015 |
| H11 | Gitleaks: `generic-api-key` en `.env` local (líneas 2, 5, 7). | A02 | Gitleaks `dir` | Bajo | Falso positivo: `.env` está en `.gitignore`, no se versiona. Mitigación: nunca subirlo. | — |
| H12 | Gitleaks y Bandit B105: JWT de ejemplo en `schemas.py:424` y `openapi.json` de la entrega (commit `747e1fb`); contraseñas de ejemplo en `schemas.py:404,410`. | A02 | Gitleaks `dir` y `git`; Bandit B105 | Bajo | Falso positivo: son ejemplos de Swagger (truncados con `...`), sin firma válida de la app. | — |
| H13 | Gitleaks en `.env.example` (línea 5 actual y línea 4 del commit `253b44f`). | A02 | Gitleaks `dir` y `git` | **Por confirmar** | Resuelto (2026-12-02). La persona dueña del repo confirmó que el valor era una contraseña real; se rotó en los 3 usuarios locales y se vació `SEED_PASSWORD` de `.env.example`. La VM de Azure usa otra, generada al desplegar (`02_desplegar_vm.sh`), así que no estaba afectada. **Riesgo aceptado:** el valor anterior sigue en el historial de git (commit `253b44f`) de un repo público; no se reescribe el historial | SC-016 |
| H14 | Bandit B608 y Semgrep: SQL armado con f-strings en `routers/riesgo.py`, `routers/modelos.py`, `cargar_demo.py` y `pipeline/predecir.py`. | A05 | Bandit; Semgrep | Bajo | Falso positivo: lo interpolado son constantes del código (`CAMPOS`, `donde`, `filtro`, `clave` de un diccionario fijo, nombres de columna del pipeline). Todos los valores del usuario van como parámetros (`:d`, `:c`, `:ids`). | — |
| H15 | ZAP 10031: atributo HTML controlable por el usuario (posible XSS), 1 caso. | A05 | ZAP baseline | Informativo | Falso positivo (2026-12-02). ZAP tomó `aForma=CON_VIOLENCIA` de la URL y lo halló en el `value` de un radio estático de `web/accidentes.html:160`. `curl 'accidentes.html?aForma=XQZ"><b>7777'` no refleja el valor (0 coincidencias) y `accidentes.js` no lee la URL; el texto de la API se escapa con `esc()` en `util.js` | por definir |
| H16 | ZAP 10049 (contenido cacheable) y 10027 (comentarios sospechosos) en el front. | A02 | ZAP baseline | Bajo | Aceptar: el front es estático y sin datos personales; `Cache-Control: no-cache` ya fuerza revalidación. Revisar los comentarios al corregir H03. | — |
| H17 | `importar-csv` recibe archivos no confiables. | A05 | Revisión | Bajo | Aceptar: límite de 1 MB, hash único por archivo, validación fila por fila, solo `ANALISTA`+, y el sistema no exporta CSV (no hay inyección de fórmulas). | — |
| H18 | Token JWT en `sessionStorage` (R14 en `docs/pendientes.md`). | A07 | Revisión | Bajo | Aceptar: lo reduce la CSP de H03 y la expiración de 30 min; la cookie `HttpOnly` con CSRF queda como límite documentado. | — |
| H19 | ZAP API: faltan `X-Content-Type-Options` y `Cross-Origin-Resource-Policy` en respuestas de la API. | A02 | ZAP API | Bajo | Corregir (middleware en FastAPI) | SC-013 |
| H20 | Comportamiento de la API cuando la BD está caída: sin probar. | A10 | Revisión | Bajo | Comprobado (2026-12-02). Con `db` detenida, `POST /auth/login` da 500 con el texto genérico «Internal Server Error» (sin traza, rutas ni SQL) y `/health` da 503 `{"status":"error","db":"error"}`. Mejora posible, no aplicada: devolver el 500 en JSON en español. Evidencia: `docs/evidencias/despues/h20-bd-detenida.txt` | por definir |
| H22 | HSTS configurado, pero la VM de Azure sirve HTTP: el navegador lo ignora sin TLS. | A04 | Revisión del despliegue | Medio | Aceptar: sin dominio ni certificado en la entrega (`docker-compose.azure.yml` publica el puerto 80). Mitigación: la sesión dura 30 min y no hay datos personales. Con TLS, HSTS ya está listo. | SC-014 |
| H23 | ZAP 10055 (`style-src 'unsafe-inline'`) y 90004 (COEP). | A02 | ZAP baseline | Bajo | Aceptar: Tailwind y Leaflet usan estilos en línea, como prevé la guía; COEP `require-corp` bloquearía las teselas de OpenStreetMap. Mitiga que `script-src` es solo `'self'`. | SC-014 |
| H21 | Servicio de IA con texto del usuario (OWASP LLM). | — | Revisión | — | No aplica: no hay LLM ni texto libre hacia el modelo. | — |

Falta: ZAP baseline contra la URL pública de Azure.

Nota: la carpeta sin versionar `192118-8_Estrada_Alvarez_2p/` contiene una copia del código anterior; Trivy y Semgrep también la escanean y por eso siguen mostrando los avisos viejos ahí. Los números de «Después» son los del código real (`api/`, `pipeline/`, `web/`).

## 4. Correcciones propuestas (pendientes de aprobación)

Cada una se registrará en `docs/solicitudes_cambio.md` con folio, fecha, estado, hallazgo, descripción, impacto por capa e implementación. El siguiente folio libre es SC-013.

| SC | Contenido | Hallazgos | Capas |
|---|---|---|---|
| **SC-013** Autenticación, pruebas y API | Ampliar las pruebas de 401/403 (ya existen `test_sin_token_401` y roles en `api/app/tests`). Swagger y `/openapi.json` solo con `ENTORNO=dev`. Cabeceras `nosniff` y CORP en la API. | H07, H19 | API, pruebas |
| **SC-014** Servidor web | En `web/nginx.conf`: CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, HSTS, `server_tokens off`, `limit_req` (429) y límite más estricto en `/api/v1/auth/login`. Mover scripts en línea a `.js` si la CSP los bloquea. | H03, H04, H05 | Despliegue, front |
| **SC-015** Contenedores y dependencias | Actualizar PyJWT, FastAPI/Starlette y pytest; correr las pruebas. `USER` sin root en `api`, `web` y `pipeline` (nginx sin root usa :8080: actualizar el target port en Azure). `requirements-dev.txt`. `--reload` solo en desarrollo. Fijar la versión de la imagen de nginx. | H01, H02, H04, H06, H10 | Despliegue, API, pruebas |
| **SC-016** Base de datos, secretos y puertos | Migración Alembic `rol_aplicacion` (`SELECT/INSERT/UPDATE/DELETE` en lo necesario, sin `CREATE`/`DROP`) y `DATABASE_URL` de la API apuntando a ese rol. No publicar `db`. Confirmar y rotar el secreto de `.env.example` si era real. En Azure: secretos con `secretref:`. | H08, H09, H13 | BD, despliegue |

## 5. Antes y después

Se llena al terminar las SC y repetir los escaneos (Fase 4).

| Herramienta | Antes (2026-11-24) | Después | Comentario |
|---|---|---|---|
| pip-audit | 38 vulnerabilidades en 3 paquetes | **0** (repetido 2026-12-02: `despues/pip-audit.txt`) | Actualización de PyJWT, FastAPI/Starlette y pytest (SC-015) |
| Trivy `api/requirements.txt` | 17 (1 crítica, 5 altas, 10 medias, 1 baja) | **0** | SC-015. `pipeline/requirements.txt`: 1 → 0 |
| Trivy Dockerfile | DS-0002 (alto) y DS-0026 (bajo) en cada uno de los 3 | DS-0002 resuelto; queda DS-0026 (bajo) | `USER` sin root (SC-015). `HEALTHCHECK`: falso positivo en `api` (lo declara compose) |
| Bandit | B608 ×9 (falso positivo), B105 (ejemplos de `schemas.py`) | B608 ×9 y B105 ×5: los mismos (14 hallazgos, 0 altos) | Sin cambio; ambos falsos positivos (H14, H12). `despues/bandit.txt` |
| Semgrep | 18 hallazgos (incluye la copia del código en `192118-8_Estrada_Alvarez_2p/`) | 9 (solo código real: `routers/modelos.py`, `routers/riesgo.py`, `pipeline/predecir.py`) | Todos el SQL con f-strings de H14 (falso positivo). `despues/semgrep.txt` |
| Gitleaks | 7 en archivos, 2 en historial | 15 en archivos y 6 en historial, **todos `generic-api-key`** | Más hallazgos porque los propios informes de `docs/evidencias/` (bandit, revision-manual) contienen el JWT de ejemplo, más `.env` local (H11), `schemas.py:424` (H12) y `.env.example` (H13, sigue por confirmar). Sin claves de nube ni tokens reales identificados. `despues/gitleaks-*.json` |
| ZAP baseline (local) | 0 fallos, 11 advertencias | 0 fallos, 5 advertencias | Cerradas: CSP, anti-clickjacking, `nosniff`, `Permissions-Policy`, versión del servidor. Quedan: 10027 y 10049 (H16, aceptados), 10031 (H15, por confirmar), 10055 y 90004 (H23, aceptados) |
| ZAP API (local) | 0 fallos, 2 advertencias | **pendiente** | SC-013: sin repetir (falta stack local con `ENTORNO` de producción) |
| ZAP baseline (Azure) | pendiente | 0 fallos, 5 advertencias, 63 pasan (2026-12-02, solo pasivo, `http://68.211.149.2`) | Quedan 10027, 10031, 10049, 10055 y 90004 (los mismos que en local). Cabeceras SC-014 presentes en la VM: `despues/cabeceras-azure.txt`. `despues/zap-base-azure.html/.txt` |
| Revisión manual: DELETE sin sesión | 401 | 401 | Ya estaba corregido; evidencia en `revision-manual.md` |
| Revisión manual: `/docs` sin sesión | 200 | 200 en Azure (público a propósito) | Decisión aceptada: Swagger público en la VM (`ENTORNO=desarrollo`) porque el examen pide la URL de documentación; sin datos sensibles. Fuera de desarrollo se mantiene cerrado |
| Revisión manual: `Server` y cabeceras en `curl -I` | `nginx/1.31.7`, sin cabeceras | `nginx` sin versión; 8 cabeceras de seguridad | SC-014 |
| Revisión manual: usuario de BD de la API | `riesgo` (dueño de la base) | `rol_aplicacion` (sin DDL) | SC-016; `test_rol_aplicacion.py` |
| Revisión manual: puertos publicados | `8000` y `5433` en todas las interfaces | `127.0.0.1` | SC-016 |
| Revisión manual: usuario de proceso | root (`api` y `web`) | `app` (10001) y `nginx` (101) | SC-015 |

## 6. Cómo se comprueba cada corrección

Se completa al implementar. Previsto:

| SC | Comprobación |
|---|---|
| SC-013 | `docker compose --profile test run --rm -e SEED_PASSWORD api_test python -m pytest app/tests` (401 y 403); `curl -i :8000/docs` → 404 fuera de desarrollo; `curl -I` de la API con `nosniff`. |
| SC-014 | **Hecho.** `docs/evidencias/despues/cabeceras-y-limite-sc014.txt` (`curl -I` con las cabeceras y sin versión; 100 `POST` seguidos al login → 31 pasan y el resto 429 en JSON); `zap-base-despues.html`; `scripts/ci.sh` → «CI: TODO OK». Falta mirar F12 con sesión (dashboard y accidentes). |
| SC-015 | **Hecho.** `docs/evidencias/despues/pip-audit-sc015.txt` («No known vulnerabilities found») y `trivy-sc015.txt`; `docker compose exec api id` → `uid=10001(app)`; `docker compose exec web id` → `uid=101(nginx)`; `scripts/ci.sh` → «CI: TODO OK». |
| SC-016 | **Hecho.** `api/app/tests/test_rol_aplicacion.py` (la API corre como `rol_aplicacion`; `DROP`/`CREATE`/`ALTER`/`TRUNCATE` fallan; historial y bitácora solo se anexan) dentro de `scripts/ci.sh` («27 passed», «CI: TODO OK»); `docker compose config` con `host_ip: 127.0.0.1` en `db` y `api`. Evidencia: `rol-aplicacion-sc016.txt`. |
