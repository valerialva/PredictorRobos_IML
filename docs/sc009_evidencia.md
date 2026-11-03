# SC-009 · Evidencia

Front: assets locales, mapa Leaflet con círculos, dashboard general y de colonia, calendario semanal, comparación de modelos, insignia de entrenamiento y CSS compartido del botón. Rama `feat/sc-009-front` (desde `feat/sc-008-multihorizonte`), un commit por capa. Plan en `docs/solicitudes_cambio.md` (SC-009).

Todo se verificó contra el stack real de Docker: `api_test` (:8001) y `web_test` (:8081, sirve `./web`) con la base `riesgo_robos_test` y `scripts/datos_prueba_riesgo.sql`; la `web` real (:8080) se reconstruyó con `docker compose up -d --build --no-deps web` y sirve los assets nuevos (200; `Dockerfile` 404). Capturas en `docs/pruebas/sc009/`.

## Dependencias aprobadas (una por una, 2026-11-03)

| # | Archivo | Origen | Tamaño |
|---|---|---|---|
| D1 | `web/vendor/tailwind.js` | Tailwind 3.4.17 (Play CDN con `forms` y `container-queries`) | 419 KB |
| D2 | `web/vendor/fonts/PlusJakartaSans.woff2` | Google Fonts (latin, 400–700) | 27 KB |
| D3 | `web/vendor/fonts/MaterialSymbolsOutlined.woff2` | Google Fonts, solo los íconos usados (`scripts/regenerar_iconos.sh`) | 16 KB |
| D4 | `web/vendor/leaflet/leaflet.{js,css}` | Leaflet 1.9.4 (unpkg) | 148 KB + 15 KB |

Descargadas una sola vez; en ejecución solo se pide a un host externo `tile.openstreetmap.org` (teselas, decisión del cliente).

## L1 · Smoke del front (`scripts/prueba_front.sh`)

| | Resultado |
|---|---|
| Antes (rojo) | `docs/pruebas/sc009/smoke_rojo.txt`: fallan CDN en las 3 páginas, `vendor/*` y `css/compartido.css` en 404, marcadores del HTML ausentes, `riesgo/resumen` inexistente. |
| Después (verde) | `docs/pruebas/sc009/smoke_verde.txt`: `TODO OK`, 48 comprobaciones. |

## L2 · `GET /v1/riesgo/resumen`

`scripts/prueba_riesgo.sh`: casos nuevos escritos antes. Rojo: 25 fallas (`docs/pruebas/sc009/riesgo_resumen_rojo.txt`). Verde: `TODO OK`, 385 comprobaciones (348 antes del SC-009; `riesgo_resumen_verde.txt`). Sin migración.

## L3–L7 · Capturas

| Captura | Qué muestra |
|---|---|
| `01-dashboard-general.jpg` | Resumen del periodo (colonias evaluadas, índice promedio y cambio, conteo por nivel, top 5), mapa y ranking; «Estimado · modelo y versión» |
| `02-mapa-circulos-por-riesgo.jpg` | Círculos por colonia: tamaño y color por índice, borde punteado = estimado, leyenda, atribución OSM; zoom máximo 15 |
| `03-dashboard-colonia-boton-regreso.jpg` | Dashboard de colonia con «Volver al dashboard general» (`#colonia=ID`; el botón Atrás del navegador también regresa: comprobado) |
| `04-calendario-semana-marcada.jpg` | Calendario de semana: la semana del puntero (2–8 feb) y la elegida (9–15 feb) se marcan completas de lunes a domingo; las demás, deshabilitadas |
| `05a-insignia-vigente.jpg`, `05b-insignia-desactualizada.png` | Insignia de entrenamiento: «Vigente» y «Posiblemente desactualizado» tras dar de alta un accidente |
| `06-comparacion-modelos.jpg`, `07-comparacion-estado-vacio.jpg` | Panel de comparación (corridas, versiones por grupo de pasos, métricas, activa) y su estado vacío |
| `08-accidentes-volver-al-modelo-predictivo.jpg` | «Volver al modelo predictivo» con el estilo compartido (`.btn-encabezado`) |
| `09-mando-sin-boton-comparar-modelos.jpg` | MANDO no ve «Comparar modelos» (la API responde 403) |

Comprobaciones en el navegador: consola sin errores (solo el `404` de `favicon.ico`, anterior al SC-009); peticiones solo a `localhost:8081` y `tile.openstreetmap.org`; ningún ícono sale como texto (44 íconos en `index.html` en todas sus vistas, 97 en `accidentes.html`).

## Hallazgos durante la verificación

- **Íconos faltantes:** el subconjunto de Material Symbols omitió `edit`, `visibility` y `find_in_page` (los arma `accidentes.js`): salían como texto en el listado. Corregido en `scripts/regenerar_iconos.sh`. Quien añada un ícono nuevo debe agregarlo ahí y volver a correrlo.
- **Caché del navegador:** `nginx.test.conf` no tenía `no-cache` y `nginx.conf` solo cubría `html|js`; un cambio de CSS o de fuente podía verse viejo. Ambos revalidan ahora `html|js|css|woff2` (el smoke lo comprueba).
- **Teselas:** el zoom del mapa se limita a 15 para que no se vean números de casa; el mapa base sigue mostrando nombres de calles (riesgo aceptado, ver SC-009).
- `scripts/prueba_api.sh` no se corrió: necesita la contraseña de la base real; el SC-009 solo agrega un endpoint de lectura a la API.
- La base real no tiene corridas de `predecir` (las versiones 34 y 35 son anteriores a `corrida_pipeline`): el panel de comparación mostraría su estado vacío; la vista poblada es la de la base de prueba.
