# Examen final: lo que falta y plan para terminarlo

Criterios: `docs/Examen_Final_Criterios_Evaluacion.pdf`. Estado al **2026-12-01**.
**Entrega por correo: miércoles 2 dic 2026, antes de las 18:00.** Presentación remota el mismo día, 18:00 a 21:00.

Leyenda: ✅ hecho · 🟡 parcial · ❌ falta · 👤 lo tienes que hacer tú (portal, cuenta o decisión) · 🤖 lo puede hacer Claude.

## 0. Bitácora de avance (2026-12-01/02)

- **Paso 1.2 hecho:** el usuario confirmó que `vm-robos` está *Running*. Apagado automático: desactivado (confirmado por el usuario). Crédito disponible: 78 USD (2026-12-01).
- **Paso 1.3 hecho:** `/`, `/api/health` y `/api/docs` responden 200 desde el Mac; evidencia en `docs/evidencias/nube/verificacion_url_publica.txt`.
- **Paso 1.1 hecho (2026-12-01 21:32-21:34, celular con LTE):** inició sesión como `analista@ejemplo.mx`, dashboard con mapa hexagonal (modelo del 1 sep 2026) y alta de un accidente (toast «Accidente registrado», quedó el #56702 en el listado). Capturas: `docs/evidencias/nube/P1_celular_01..04_*.png`. El primer fallo fue de red/navegador del celular, no del servidor (puerto 80 abierto, 443 sin HTTPS). Riesgo: si el comité fuerza `https://` no abrirá; avisar que usen `http://`.
- **Nota:** quedaron registros de prueba (#56701, #56702) en la BD de la nube; inofensivos, o eliminarlos con `admin@ejemplo.mx` antes de la presentación si se quiere el conteo original.
- **Paso 1.4 pendiente 👤:** ensayar la frase del baseline.

- **Paso 2.2 (Lector) hecho 2026-12-02 03:42 UTC:** `az role assignment create` para `28008@iberoleon.edu.mx`, rol Reader, ámbito `rg-robos-leon` (assignment `a01e6d9e-395a-4fd4-9238-d759d70a5b14`). 
- **Paso 2.3 (etiquetas) hecho:** los 7 recursos de `rg-robos-leon` llevan `proyecto=robos-leon curso=ingenieria-software entorno=examen responsable=192118-8` (convención propia; no se verificó contra el Tema 8).
- **Paso 2.2 presupuesto hecho:** `az consumption budget create` no acepta `--notifications` en Cloud Shell; se creó con `az rest` (API Microsoft.Consumption 2023-05-01): `presupuesto-robos`, 20 USD/mes, 2026-12-01 a 2027-12-01, alertas reales al 50, 80 y 100 % a `192118-8@iberoleon.edu.mx`.
- **Paso 2 (A4) completo:** capturas `A4_01_lector_iam.png`, `A4_02_etiquetas.png` y `A4_03_presupuesto.webp` (`presupuesto-robos`, 20 USD/mes, ámbito `rg-robos-leon`) en `docs/evidencias/nube/`. Las alertas al 50/80/100 % se comprobaron en la salida de `az rest`, no en captura.
- **Aviso de costo:** esa misma pantalla muestra previsión de 76.39 USD para el mes y 1.70 USD gastados; el crédito es 78 USD. Vigilar que no se agote antes de la calificación (A1).

- **Paso 3 (hecho por Claude, 2026-12-02):** repetidos en `docs/evidencias/despues/`: Gitleaks (archivos e historial), Semgrep, Bandit, pip-audit (0 vulnerabilidades), ZAP baseline pasivo contra `http://68.211.149.2` (0 fallos, 5 advertencias) y `curl -I` de la VM (cabeceras SC-014 ya desplegadas). La tabla «Antes y después» de `docs/seguridad.md` ya está llena con esos datos.
- **Paso 3 NO hecho:** (a) ZAP API local (SC-013) sin repetir; (b) 3.1, confirmar en la VM que SC-016 está aplicada (`APP_DB_PASSWORD`, API como `rol_aplicacion`): requiere SSH/Cloud Shell, 👤; (c) **H13** `.env.example`: no lo leí; 👤 decidir si el valor de `SEED_PASSWORD` (línea 5) es real y rotarlo; (d) H15 y H20 sin revisar aún (paso 4).

- **Paso 3.1 hecho (2026-12-02):** `az vm run-command` en `vm-robos`: el `DATABASE_URL` de la API empieza con `postgresql+psycopg://rol_aplicacion:***` (SC-016 aplicada). El commit exacto de la VM no se leyó (`git` falló por «dubious ownership» al correr como root); lo deducen las cabeceras SC-014 de `docs/evidencias/despues/cabeceras-azure.txt`. SC-013 a SC-016 quedan **desplegadas en Azure el 2026-12-02** (anotado también en `docs/seguridad.md`).
- **Paso 4 (hecho por Claude, 2026-12-02):** H13, H15 y H20 sin «por confirmar» en `docs/seguridad.md`; SC-013 registrada en `docs/solicitudes_cambio.md` con la decisión de Swagger público. H13: el usuario rotó `SEED_PASSWORD` (el valor sigue en el historial público de git, commit `253b44f`: riesgo aceptado; la VM usa una clave distinta, generada al desplegar). **No pude comprobar yo que `.env.example` quedó vacío** (regla de acceso): 👤 confirmarlo. H15: falso positivo. H20: sin traza.
- **Paso 4 NO hecho:** la fila «ZAP API (local)» de `seguridad.md` sigue «pendiente».
- **Paso 5 (hecho por Claude, 2026-12-02):** `docs/pruebas/prompt_contexto.md` creado (**reconstruido**: el original no se conservó; el archivo lo dice); sección 5 «Dudas resueltas» añadida a `contexto_pruebas.md`; ningún requisito «Sin casos» en la trazabilidad; copiada `CP-04_nube_redirige_a_login.jpg` a `evidencias/nube/` (la matriz la cita ahí); los 30 casos tienen evidencia local existente.
- **Paso 5, DEF-01 y DEF-02 corregidos (SC-018):** `api/app/deps.py` (manejador de `DataError`; causa: `tipo_robo.id_tipo_robo` es `smallint` y 999999 desborda) y traducción de los 422 en inglés; 4 pruebas nuevas en `test_accidentes.py`; `pytest` 60 pasadas con la base recreada (`scripts/prueba_riesgo.sh`: «TODO OK»); evidencia `docs/evidencias/CP-12_CP-22_despues_def01_def02.txt`; SC-018 registrada en `solicitudes_cambio.md`. Matriz xlsx actualizada: 29 aprobados y 1 bloqueado, defectos cerrados, criterio de salida «Cumple» (mi cálculo en Python).
- **Paso 5 NO hecho:** (a) **SC-018 sin desplegar en Azure** (`04_actualizar_vm.sh` en la VM, 👤, y repetir `curl` contra la URL pública; hasta entonces la nube sigue dando 500 en DEF-01); (b) CP-25: la parte API se repitió con `scripts/prueba_riesgo.sh` (`evidencias/CP-25_prueba_riesgo.txt`), la de pantalla (aviso del dashboard sin modelo) no; sigue Bloqueado, 👤 probarla o aceptar el motivo escrito; (c) 👤 abrir el xlsx en Excel y revisar formato y fórmulas (lo edité con openpyxl); (d) nada commiteado, incluidos `deps.py`, `test_accidentes.py` y el xlsx.

## 1. Resumen por criterio

| Criterio | Pts | Estado | Qué falta |
|---|---|---|---|
| A1 App pública de punta a punta | 15 | 🟡 | Probar desde otro equipo o celular; VM encendida hasta que publiquen calificaciones |
| A2 Funcionalidad con ML en la nube | 10 | 🟡 | Funciona con `BASELINE_PROMEDIO`; preparar cómo explicarlo (no es un modelo entrenado) |
| A3 Despliegue documentado | 8 | 🟡 | Carpeta `azure/` y README listos; falta el diagrama de despliegue en el DAR |
| A4 Gobierno y costos | 7 | ❌ | Rol de Lector, etiquetas y presupuesto con alertas (capturas) |
| B1 Escaneos antes y después | 4 | 🟡 | Faltan «después» de Semgrep, Gitleaks, Bandit, ZAP API y ZAP en Azure |
| B2 Matriz de hallazgos | 3 | 🟡 | H13, H15 y H20 «por confirmar»; llenar tabla «después» |
| B3 Correcciones comprobadas y desplegadas | 3 | 🟡 | Confirmar SC-013 a SC-016 en la VM; registrar SC-013 en `solicitudes_cambio.md` |
| C1 `contexto_pruebas.md` | 3 | 🟡 | Falta el prompt usado (`prompt_contexto.md`) |
| C2 Matriz de pruebas | 4 | 🟡 | Revisar trazabilidad sin «Sin casos»; CP-25 bloqueado; coherencia de métricas |
| C3 Defectos y evidencias | 3 | 🟡 | DEF-01 y DEF-02 abiertos; revisar que cada caso tenga captura |
| D1 Parcial 1 | 8 | ❌ | Reunir plan, `prompt_prototipo.md` (no existe) y prototipo; atender observaciones |
| D2 Parcial 2 | 12 | 🟡 | Reunir la entrega, atender observaciones y que `docker compose up --build` levante |
| E Presentación | 20 | ❌ | Guion de 10 min no técnico, demo en la URL pública y video de respaldo |
| Entrega | — | ❌ | Carpeta OneDrive de 12 secciones y correo |

Regla clave: si la nube no funciona el día de la presentación, la sección A vale 0 y el máximo es 6.0.

## 2. Plan por pasos

El orden prioriza lo que más puntos pesa y lo que desbloquea otras cosas. Los tiempos son estimados.

### Paso 1. Dejar la nube lista (A1, A2) · ~45 min

1. 👤 Abrir `http://68.211.149.2` desde el celular con datos móviles: iniciar sesión, crear un registro y ver el dashboard de riesgo.
2. 👤 En el portal, confirmar que la VM `vm-robos` está *Running* y que no tiene apagado automático. Anotar el crédito disponible.
3. 🤖 Confirmar que `/api/health` y `/api/docs` responden y guardar la salida en `docs/evidencias/nube/`.
4. 👤 Ensayar con el comité: el modelo activo es el baseline (media móvil) porque ningún candidato superó el criterio D21. Frase para decir: «el sistema compara modelos y se queda con el más simple cuando ninguno lo supera».

Listo cuando: el flujo con ML funciona desde el celular y la VM sigue encendida.

### Paso 2. Gobierno y costos (A4) · ~30 min · 👤

1. Pedir al profesor su correo de Azure o Entra para el rol de Lector.
2. En Cloud Shell: `PROFESOR_EMAIL=... ALERTA_EMAIL=... bash azure/scripts/03_gobierno.sh`. Si el presupuesto falla por la suscripción, crearlo en el portal (*Cost Management + Billing → Budgets*) con alertas al 50, 80 y 100 %.
3. Ajustar las etiquetas a la convención del Tema 8 si es distinta (están en `01_crear_vm.sh` y `03_gobierno.sh`).
4. Capturas en `docs/evidencias/nube/`: asignación de Lector (IAM del grupo `rg-robos-leon`), recursos con etiquetas, presupuesto con alertas.

Listo cuando: las 3 capturas existen.

### Paso 3. Seguridad en la nube (B1, B3) · ~1 h

1. 🤖 Confirmar en la VM que SC-016 está aplicada: `APP_DB_PASSWORD` en `.env` y la API corre como `rol_aplicacion`. Si no, `04_actualizar_vm.sh`.
2. 🤖 ZAP baseline (solo pasivo) contra `http://68.211.149.2` y `curl -I` de la URL pública. Guardar en `docs/evidencias/despues/`.
3. 🤖 Repetir Semgrep, Gitleaks, Bandit, pip-audit y ZAP API local sobre el código actual. Guardar en `docs/evidencias/despues/`.
4. 👤 Revisar H13: ¿el valor de `.env.example` es real? Si lo es, rotarlo en local y en la VM. El archivo tiene cambios sin commit: verlos antes.
5. 🤖 H15: localizar el XSS marcado por ZAP 10031 y confirmar que se escapa. H20: detener `db` y revisar que la API no filtre trazas.

Listo cuando: cada herramienta tiene archivo en `antes/` y en `despues/`, o una nota de por qué no aplica.

### Paso 4. Cerrar la matriz de hallazgos (B2, B3) · ~30 min · 🤖

1. Quitar «Por confirmar» de H13, H15 y H20 con su decisión.
2. Llenar la tabla «Antes y después» de `docs/seguridad.md` con los resultados del paso 3 y la fila de ZAP en Azure.
3. Registrar SC-013 en `docs/solicitudes_cambio.md` (hoy no aparece) y decidir si Swagger queda público (lo pide A3) y dejarlo escrito como decisión aceptada.
4. Cada SC con el comando o la prueba que la demuestra y la nota «desplegada en Azure el <fecha>».

### Paso 5. Pruebas (C1 a C3) · ~1 h 30

1. 🤖 Crear `docs/pruebas/prompt_contexto.md` con el prompt que usaste para generar el contexto. Si no lo tienes, reconstruirlo desde la estructura de `contexto_pruebas.md`.
2. 🤖 Revisar la matriz: hoja de trazabilidad sin «Sin casos», métricas y criterio de salida coherentes con los 30 casos (27 aprobados, 2 fallidos, 1 bloqueado).
3. 🤖 DEF-01 (500 con `id_tipo_robo` inexistente) y DEF-02 (422 en inglés): corregirlos como solicitud de cambio, o dejarlos abiertos con severidad y justificación. Corregirlos cuesta poco y mejora C3.
4. 👤 CP-25: probarlo o dejar el motivo del bloqueo por escrito.
5. 🤖 Verificar que cada caso ejecutado tenga captura (`CP-01.png`, …) y que muestre lo que dice el resultado obtenido.

Listo cuando: ningún requisito «Sin casos» y cada caso ejecutado tiene evidencia.

### Paso 6. Diagrama de despliegue (A3) · ~30 min

1. 🤖 Añadir al `docs/Riesgo_Robos_Leon_Diagramas.drawio` una página con: Internet → VM `vm-robos` (puerto 80) → nginx `web` → `api` → `db`, dentro de `rg-robos-leon`.
2. 👤 Abrirlo en draw.io y exportar el PNG (el DAR actualizado va en `02_Arquitectura/`).

### Paso 7. Expediente de los parciales (D1, D2) · ~2 h

1. 👤 Reunir las retroalimentaciones de los parciales 1 y 2.
2. 🤖 Parcial 1: plan de proyecto (`docs/planProyecto_v1.1.docx` o `planProyecto.docx`), prototipo (`prototipo/`) y **`prompt_prototipo.md`** (no existe en el repo: reconstruirlo con rol, contexto, restricciones, formato, iteración y trazabilidad, según la rúbrica).
3. 🤖 Parcial 2: C4 y DAR, DER y diccionario, `objetos_bd.sql`, diseño de API y `openapi.json`, `solicitudes_cambio.md`, bitácora de prompts.
4. 🤖 `00_LEEME.md` con la tabla **«Observaciones atendidas»** (criterio, observación, qué cambiaste, archivo). Lo que no esté ahí se califica como estaba.
5. 🤖 Probar en una copia limpia: `cp .env.example .env` y `docker compose up --build` (regla 7: si no levanta, C2 queda Insuficiente).

### Paso 8. Armar la carpeta de entrega · ~45 min · 🤖

Carpeta `192118-8_Estrada_Alvarez_Final/` (nombres exactos del PDF), sin `.env`, `node_modules/` ni `__pycache__/`:

| Carpeta | Contenido |
|---|---|
| `00_LEEME.md` | Nombre, matrícula, proyecto, URLs, proveedor y tabla de observaciones |
| `01_Plan_y_Prototipo/` | Plan, `prompt_prototipo.md`, prototipo |
| `02_Arquitectura/` | C4 y DAR con despliegue |
| `03_Datos/` | DER, DDA, `objetos_bd.sql` |
| `04_API/` | `Diseno_API.md`, `openapi.json` |
| `05_Codigo/` | Proyecto completo, `azure/`, compose, `.env.example`, `CLAUDE.md`, README |
| `06_Cambios/` | `solicitudes_cambio.md` (con las de seguridad) |
| `07_IA/` | `bitacora_prompts.md` |
| `08_Nube/` | `urls.md`, `capturas/`; no lleva `justificacion_proveedor.md` porque usas Azure |
| `09_Seguridad/` | `seguridad.md`, `evidencias/antes/` y `despues/` |
| `10_Pruebas/` | `prompt_contexto.md`, `contexto_pruebas.md`, `matriz_pruebas.xlsx`, `evidencias/` |
| `11_Presentacion/` | Archivo de la presentación |

La carpeta actual `192118-8_Estrada_Alvarez_2p/` es la del parcial: no la mezcles, parte de una nueva.

### Paso 9. Presentación (E) · ~1 h 30

1. 🤖 Guion de 10 minutos en lenguaje no técnico, con tiempos: problema y a quién afecta (2 min) → objetivo y alcance, qué no hace (1 min) → demo en la nube del flujo y del dashboard de riesgo (4 min) → valor y beneficio (2 min) → cierre (1 min).
2. 🤖 Diapositivas cortas (`11_Presentacion/`).
3. 👤 Ensayar con cronómetro y preparar respuestas a: qué tan confiable es el índice, por qué un baseline, subregistro de denuncias, privacidad (sin calles ni datos personales).
4. 👤 Grabar un video corto de la demo en la nube como plan B. No sustituye A1.

### Paso 10. Envío · ~20 min · 👤

1. Subir la carpeta a OneDrive de la cuenta Ibero y compartirla con lectura al correo del profesor.
2. Correo desde la cuenta estudiantil a `28008@iberoleon.edu.mx`, asunto `IS – Examen Final – Matrícula – Nombre completo`. Cuerpo: enlace de OneDrive, nombre del proyecto, proveedor (Azure), URL del front y de `/api/docs`, y un usuario de prueba (por ejemplo `analista@ejemplo.mx` con su contraseña; va en el correo, no en la carpeta).
3. Enviarlo antes de las 18:00 del 2 dic. Conectarse a la reunión 10 minutos antes de tu turno.

## 3. Calendario sugerido

| Cuándo | Pasos |
|---|---|
| Hoy (1 dic), tarde | 1, 2, 3 |
| Hoy, noche | 4, 5, 6 |
| Mañana (2 dic), mañana | 7, 8, 9 |
| Mañana, antes de las 17:00 | 10 (con margen para fallos) |
| Mañana, 17:30 | Probar la URL una última vez desde otro equipo |

## 4. Riesgos

| Riesgo | Efecto | Mitigación |
|---|---|---|
| VM apagada o sin crédito el día de la presentación | A = 0 y máximo 6.0 | Revisar el estado de la VM al empezar y justo antes de tu turno |
| El comité nota que el modelo es un baseline | A2 y E3 bajan | Explicarlo como decisión de ingeniería (D21), no como falla |
| Hay `.env` real o secretos en la carpeta | Penalización | Revisar con Gitleaks antes de subir la carpeta |
| Cambios sin commit (`.env.example`, matriz) | Se pierde trabajo o se entrega mezclado | Hacer commit antes de copiar a la carpeta de entrega |
| No se levanta con `docker compose up --build` en una copia limpia | C2 de D2 Insuficiente | Probar en una carpeta nueva en el paso 7 |
| No poder explicar una parte de la entrega | Ese criterio baja un nivel | Leer `seguridad.md`, la matriz y el diagrama antes de la presentación |
