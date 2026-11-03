# Pruebas del dashboard predictivo (SC-005) contra el stack real

Fecha: 2026-11-02 (local). Navegador del panel integrado, usuario `admin@ejemplo.mx` (seed).
Base real: `http://localhost:8080`, modelos activos versión 34 (`DIA`, `dia-3c1aeb46b9be`) y 35 (`SEMANA`, `semana-cb03d89c11cf`), ambos `BASELINE_PROMEDIO`, datos hasta 2026-08-31.
Base de prueba (pasos 9 transición y 10): `http://localhost:8081` (perfil `test`, base `riesgo_robos_test`, versiones sintéticas `dia-prueba` y `semana-prueba`).
Capturas en `docs/pruebas/predictivo/`. Hubo dos rondas: la 1.ª (pasos 1-7) detectó fallas; se corrigieron H1 y H3 y la 2.ª repitió H1 y H3 y recorrió los pasos 8-10. Los resultados de abajo son los de la 2.ª ronda.

## Resumen

| # | Paso | Resultado |
|---|------|-----------|
| 1 | Ficha del modelo | OK |
| 2 | Ranking vs. MCP (top 5, día 2026-06-15) | OK, coincide |
| 3 | Detalle con serie histórica real | OK, coincide con la BD |
| 4 | Fecha sin predicciones | OK tras la corrección (H3, H4) |
| 5 | `stop api` → error → `start api` → Reintentar | OK |
| 6 | Alta de accidente → aviso de desactualizado | OK; transición probada en base de prueba (paso 9) |
| 7 | Sin calle ni registros individuales | OK en dashboard y API; el listado sí muestra registros (H6) |
| 8 | Semana: rangos lun-dom, ranking vs. MCP | OK, coincide |
| 9 | Alta → aviso para el modelo diario y el semanal | OK (transición sin aviso → con aviso probada en base de prueba) |
| 10 | Un solo modelo activo | OK tras la corrección de H8 (antes: funcionaba pero no lo decía con claridad) |

## Verificación de las correcciones (repetidas desde cero)

- **H1 — caché de JS: corregido.** `web/nginx.conf` envía `Cache-Control: no-cache` + `ETag` en `index.html`, `accidentes.html`, `login.html` y `js/*.js` (`curl -I`). En el navegador, una navegación normal a `index.html` revalida los scripts: `util.js`, `auth.js`, `api.js` y `dashboard.js` responden `304 Not Modified` (no se sirve de caché a ciegas). La página ya no llama a `/modelo/estado`.
- **H3 — datos de la fecha anterior al no haber predicciones: corregido.** Con la colonia «Santa Maria Del Granjeno» seleccionada en 2026-06-15 (`r2_H3_antes_detalle_con_prediccion.jpg`) y al pasar a 2025-12-15 (`r2_H3_despues_sin_prediccion.jpg`): mensaje «No hay predicciones para 2025-12-15 en la granularidad dia; hay del 2026-01-01 al 2026-09-01.» en lista y mapa, 0 puntos en el mapa, detalle «Sin dato» / «Sin predicción para este periodo» con el histórico de la fecha elegida, y sin botón «Reintentar» (H4).
- **H8 — un solo modelo activo sin explicación visible: corregido.** `renderFicha` en `web/js/dashboard.js` añade en la ficha «Solo hay modelo semanal: no hay un modelo activo para la vista Día, por eso ese botón está desactivado.» (o «diario» / «Semana»). Verificado en la base de prueba con solo semana (`10c_H8_corregido_solo_semana.jpg`) y solo día (`10d_H8_corregido_solo_dia.jpg`); con ambos modelos activos (prueba y base real) el texto no aparece.
- **Pendiente en H1:** `web/nginx.test.conf` (el front de la base de prueba, `:8081`) no tiene el `no-cache`; solo afecta a ese entorno (H9).

## Hallazgos abiertos

- **H2 (media) — transición del aviso en la base real no concluyente.** En la base real el aviso ya estaba activo antes del alta (las pruebas de `scripts/prueba_api.sh` modificaron datos después de entrenar). Se probó la transición completa en la base de prueba (paso 9).
- **H5 (baja) — leyenda del mapa solapada** a ~1024 px de ancho (`02b_leyenda_solapada.jpg`). En el ancho angosto del panel de prueba no se reproduce.
- **H6 (decisión) — `accidentes.html` lista registros individuales** (ID, fecha, tipo, colonia, forma, origen; sin calle ni datos personales). Choca con el paso 7 si el criterio aplica a todas las pantallas.
- **H7 (baja) — fecha de entrenamiento en UTC.** «Entrenado el 3 nov 2026» cuando en hora local fue el 2 nov (19:11).
- ~~**H8**~~ corregido (ver arriba).
- **H9 (baja, nuevo) — `web/nginx.test.conf` sin `Cache-Control: no-cache`**, mismo problema que H1 pero solo en `:8081`.
- **Nota (no es falla):** «1082 en vista» incluye las colonias sin predicción ese día (puntos grises); ese día hay 973 con predicción.

## Detalle por paso

### 1. Ficha del modelo — OK
Visible: «Modelo activo · Vista: Día», `BASELINE_PROMEDIO · versión dia-3c1aeb46b9be`, entrenado el 3 nov 2026, datos hasta 31 ago 2026, predicciones del 1 ene al 1 sep 2026, «Recall@20 en la prueba: 0.115», advertencia de subregistro y uso responsable. El texto de la página no contiene «simulad». `01_ficha_modelo.jpg`.

### 2. Ranking vs. MCP (día) — OK
Fecha 2026-06-15, vista Día. MCP `postgres` sobre `prediccion_riesgo` (versión 34, esa fecha, por `posicion_ranking`):

| Pos. | Pantalla | MCP (`score_riesgo`) |
|---|---|---|
| 1 | Zona Centro, 100.0 | Zona Centro, 100.00 |
| 2 | Santa Maria Del Granjeno, 99.0 | Santa Maria Del Granjeno, 99.00 |
| 3 | Los Arcos, 99.0 | Los Arcos, 99.00 |
| 4 | De Santiago, 99.0 | De Santiago, 99.00 |
| 5 | Guadalupe, 99.0 | Guadalupe, 99.00 |

La BD tiene 973 predicciones para esa fecha (pantalla: «#121 de 973 colonias»). `02_ranking_2026-06-15.jpg`.

### 3. Detalle desde el mapa — OK
Clic en un punto: «Colonia La Piscina», 86.0/100, #121 de 973, «Histórico de robos reportados · 2 en 30 días». En `v_accidentes_activos` la colonia 512 tiene 2 robos en esos 30 días (24 may y 12 jun). Histórico y estimado están rotulados. `03_detalle_colonia.jpg`.

### 4. Fecha sin predicciones — OK tras la corrección
Ver «Verificación de las correcciones» (H3, H4). Captura de la 1.ª ronda con la falla: `04_sin_predicciones.jpg`. Nota: el selector de fecha tiene `min=2026-01-01` y `max=2026-09-01`, así que el caso solo se alcanza escribiendo la fecha a mano o por script.

### 5. API detenida — OK
`docker compose stop api` y recarga: banner «No se pudo cargar el modelo activo. Error del servidor. Intente de nuevo en un momento.» y «Reintentar» en ranking y mapa (`05a_api_detenida.jpg`). Tras `docker compose start api` (lista en ~6 s) y «Reintentar» se recupera todo (`05b_reintentar_ok.jpg`).

### 6. Alta de accidente — OK
Alta por «Registrar accidente» (`06a_alta_formulario.jpg`, `06b_alta_listado.jpg`, `06c_dashboard_aviso.jpg`); ver paso 9 para la transición.

### 7. Sin calle ni registros individuales — OK con matiz (H6)
- Dashboard: sin calle/domicilio/dirección salvo el aviso («sin calle»); solo agregados por colonia.
- API: `/riesgo/ranking`, `/riesgo/mapa`, `/riesgo/colonias/{id}`, `/incidencia/series`, `/accidentes/{id}` y su historial no traen calle, domicilio ni dirección.
- `accidentes.html` lista registros individuales (por diseño, sin calle ni datos personales).

### 8. Selector en Semana — OK
- Al pasar a «Semana» el control de fecha se convierte en una lista de 35 semanas, todas de lunes a domingo (de «5 ene 2026 – 11 ene 2026» a «31 ago 2026 – 6 sep 2026»); la ficha cambia a «Vista: Semana (lunes a domingo)», `semana-cb03d89c11cf`, predicciones «5 ene 2026 al 31 ago 2026», Recall@20 0.128. `08_semana_selector_y_ficha.jpg`.
- Se eligió «15 jun 2026 – 21 jun 2026» desde la lista. El ranking cambió respecto del diario (el diario del 15 jun tenía Los Arcos, De Santiago, Guadalupe; el semanal, otras).
- MCP (versión 35, `fecha_objetivo = 2026-06-15`, `horizonte = SEMANA`, 973 predicciones):

| Pos. | Pantalla | MCP (`score_riesgo`) |
|---|---|---|
| 1 | Zona Centro, 100.0 | Zona Centro, 100.00 |
| 2 | Jardines de Jerez, 99.0 | Jardines de Jerez, 99.00 |
| 3 | Los Troncosos (San Jose De Duran), 99.0 | Los Troncosos (San Jose De Duran), 99.00 |
| 4 | Santa Maria Del Granjeno, 99.0 | Santa Maria Del Granjeno, 99.00 |
| 5 | Obrera, 99.0 | Obrera, 99.00 |

Orden y valores idénticos. (En la fecha de una semana, la predicción se guarda con el lunes como `fecha_objetivo`.)

### 9. Alta → aviso en modelo diario y semanal — OK
- **Base real** (`:8080`): nuevo alta #56768 (2026-11-02, «requiere verificación») por el formulario (`09a_alta_real.jpg`). `GET /modelos/activo` devuelve `datos_modificados_desde_entrenamiento: true` para `dia` y para `semana`, y el dashboard muestra el aviso «El modelo puede estar desactualizado…» tanto en la vista Día como en la Semana (`09b_real_aviso_semana.jpg`). Como ya estaba activo desde antes, no demuestra la transición.
- **Base de prueba** (`:8081`, ambos modelos activos con `entrenado_en = now()`): antes del alta, Día y Semana **sin aviso** (`09c_prueba_sin_aviso_antes.jpg`). Alta por el formulario del Listado (`09d_prueba_alta.jpg`, «Accidente registrado.»). Al volver al dashboard, aviso en **Día y en Semana** (`09e_prueba_aviso_despues.jpg`). Transición confirmada para los dos modelos.
- El aviso se muestra por vista (no hay uno que nombre ambos modelos a la vez); cada vista usa la fecha de entrenamiento de su propio modelo.

### 10. Un solo modelo activo (base de prueba) — funciona, pero poco claro (H8)
- Solo `semana-prueba` activo: la pantalla arranca en Semana (no en el Día por defecto), con su ficha, ranking (`Colonia Prueba B` 100.0, `Colonia Prueba A` 50.0) y el botón «Día» deshabilitado (`10a_solo_semana.jpg`). No hay error ni pantalla rota.
- Solo `dia-prueba` activo: arranca en Día con su ficha y ranking; «Semana» deshabilitado (`10b_solo_dia.jpg`).
- Esa ronda detectó que faltaba un mensaje visible para la otra granularidad (H8); ya corregido, ver «Verificación de las correcciones». En la API, `/riesgo/ranking?granularidad=dia` sin modelo diario responde 404 «No hay un modelo activo…» y `/modelos/activo` devuelve solo el modelo que existe (probado por `scripts/prueba_riesgo.sh`).
- Tras la prueba: ambos modelos de la base de prueba quedaron inactivos y `api_test` / `web_test` detenidos (como estaban).

## Datos de prueba que quedaron en la base real
`robo_reportado` #56767 y #56768 (vigentes, `requiere_verificacion = true`, colonia La Piscina, 2026-11-02). Elimínalos con motivo desde `accidentes.html` si no los quieres. En la base de prueba quedó un accidente más (se borra al correr `scripts/prueba_riesgo.sh`).
