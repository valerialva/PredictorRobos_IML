# Variables del modelo

Variables de cada fila (colonia, periodo D). **Regla única:** solo usan datos de periodos anteriores a D; el calendario sale de la fecha de D, que se conoce de antemano y no depende de ningún registro. Todas se calculan sobre el conteo total de robos de la colonia (`robos` del panel) y son iguales para cada colonia por separado. Estado: **implementada** en `pipeline/pipeline/variables.py` (D18 en `decisiones.md`).

## Día

D es un día. «D-k» es el día k días antes de D.

| Variable | Definición | Ventana | Por qué no usa datos de D ni posteriores |
|---|---|---|---|
| `dia_semana` | Día de la semana de D (0 = lunes … 6 = domingo). | Ninguna (calendario). | Se deduce de la fecha de D, no de registros. |
| `mes` | Mes de D (1–12). | Ninguna (calendario). | Se deduce de la fecha de D. |
| `dia_mes` | Día del mes de D (1–31). | Ninguna (calendario). | Se deduce de la fecha de D. |
| `rezago_1` | Robos de la colonia en D-1. | 1 día: D-1. | Lee el conteo del día anterior desplazado un periodo; D no entra. |
| `rezago_7` | Robos de la colonia en D-7. | 1 día: D-7. | Un día completo anterior a D. |
| `rezago_14` | Robos de la colonia en D-14. | 1 día: D-14. | Un día completo anterior a D. |
| `rezago_28` | Robos de la colonia en D-28. | 1 día: D-28. | Un día completo anterior a D. |
| `suma_7` | Suma de robos de la colonia de D-7 a D-1. | 7 días que terminan en D-1. | El conteo se desplaza un día antes de sumar, así que la ventana termina en D-1 y D no está dentro. |
| `suma_14` | Suma de robos de la colonia de D-14 a D-1. | 14 días que terminan en D-1. | Igual que `suma_7`, con 14 días. |

## Semana

D es una semana ISO (de lunes a domingo; `periodo` es su lunes). «W-k» es la semana k semanas antes de D: completa, y la última termina el domingo anterior a D.

| Variable | Definición | Ventana | Por qué no usa datos de D ni posteriores |
|---|---|---|---|
| `semana_iso` | Número de semana ISO de D (1–53). | Ninguna (calendario). | Se deduce de la fecha del lunes de D. |
| `mes` | Mes del lunes de D (1–12). | Ninguna (calendario). | Se deduce de la fecha del lunes de D. Una semana que cruza de mes se asigna al mes de su lunes. |
| `rezago_1` | Robos de la colonia en la semana W-1. | 1 semana: W-1. | Semana completa anterior a D. |
| `rezago_2` | Robos de la colonia en la semana W-2. | 1 semana: W-2. | Semana completa anterior a D. |
| `rezago_4` | Robos de la colonia en la semana W-4. | 1 semana: W-4. | Semana completa anterior a D. |
| `suma_2` | Suma de robos de la colonia en W-2 y W-1. | 2 semanas que terminan en W-1. | Se desplaza una semana antes de sumar; D no está dentro. |
| `suma_4` | Suma de robos de la colonia de W-4 a W-1. | 4 semanas que terminan en W-1. | Igual que `suma_2`, con 4 semanas. |

Equivalencias con el día: los rezagos de 1, 2 y 4 semanas son los de 7, 14 y 28 días, y las ventanas de 2 y 4 semanas son las de 14 y 28 días. No hay ventana de 1 semana porque es igual a `rezago_1`.

### Ejemplo semanal calculado a mano

Una colonia con estos robos por semana (semana 0 a 7). Una celda vacía es un valor faltante.

| Semana | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| `robos` (no es variable de la fila) | 3 | 0 | 5 | 2 | 7 | 1 | 4 | 6 |
| `rezago_1` |  | 3 | 0 | 5 | 2 | 7 | 1 | 4 |
| `rezago_2` |  |  | 3 | 0 | 5 | 2 | 7 | 1 |
| `rezago_4` |  |  |  |  | 3 | 0 | 5 | 2 |
| `suma_2` |  |  | 3 | 5 | 7 | 9 | 8 | 5 |
| `suma_4` |  |  |  |  | 10 | 14 | 15 | 14 |

Por ejemplo, en la semana 4 `rezago_2` vale 5 (los robos de la semana 2) y `suma_2` vale 7 (5 de la semana 2 más 2 de la semana 3); los 7 robos de la propia semana 4 no aparecen en ninguna de sus variables.

### Qué comprueban las pruebas (`tests/test_variables.py`, parametrizadas con `dia` y `semana`)

- Cambiar o añadir robos del periodo W no modifica ninguna variable de la fila W (sí las del periodo siguiente).
- Si se borran los conteos desde W en adelante (con ceros o con faltantes) y se recalcula, las variables de W son idénticas.
- El ejemplo de arriba, con los valores a mano.
- Los primeros 4 periodos semanales (28 días) quedan como valores faltantes, y `descartar_sin_historia` los quita. `evaluar.py` además excluye del entrenamiento de cada ventana cualquier fila con una variable faltante.

## Primeros periodos de cada colonia, donde no existen los rezagos

- **No se rellenan con 0.** Un 0 significa «ese día no hubo robos»; en esos periodos lo que falta es el dato. `construir_variables` los deja como `NaN`: `rezago_k` no existe para los primeros k periodos y la ventana de w periodos que termina en D-1 exige w periodos previos.
- `descartar_sin_historia` quita las filas con cualquier variable en `NaN` y devuelve cuántas quitó. El rezago de 28 días es el que más exige, así que se pierden **28 días** (o **4 semanas**) por colonia.
- **Con los datos de hoy** (panel con corte 2026-08-31): día, del 2020-01-01 al 2020-01-28 (el primer día completo es el 2020-01-29): 28 × 973 = 27,244 filas, el 1.15 % de las 2,369,255. Semana, las 4 primeras semanas (lunes 2020-01-06 a 2020-01-27; la primera completa es la del 2020-02-03): 4 × 973 = 3,892 filas, el 1.15 % de 337,631.
- Todas las colonias empiezan en la misma fecha porque el panel es una malla uniforme. Una colonia sin registros al principio de la serie tiene ceros reales (la vista no muestra robos); no se distingue de una colonia «nueva».
- Las ventanas de validación son los últimos 270 días o 39 semanas, así que ninguna fila descartada cae en validación. Cada corrida reporta cuántas filas se descartan.

## Cambios que hizo esto en el código

- Se eliminaron `robos_ult1`, `top_ult1`, `media_historica`, `media_<w>` y `top_<w>`. Las variables ya no usan la etiqueta; la columna `etiqueta` solo pasa de largo como objetivo.
- `baseline.py` ya no lee `media_<ventana>` de las variables: calcula su propia media móvil (28 días o 4 semanas, hasta la ventana disponible y 0 sin historia) del panel, y `agregar_baseline` la une a las variables. Sus pruebas pasaron a `tests/test_baseline.py`.
- Los resultados del baseline no cambian (recall@20 idéntico): los periodos descartados quedan fuera de las ventanas de validación. Los modelos futuros usarán solo estas variables.

## Opcionales propuestas (no agregadas)

Contexto de la ciudad. Todas usan datos hasta D-1 y no necesitan datos nuevos:

- `ciudad_rezago_1`: total de robos de la ciudad en D-1. Captura picos de actividad que afectan a todas las colonias.
- `ciudad_suma_7`: total de la ciudad de D-7 a D-1.
- `participacion_28`: parte de la ciudad que le tocó a la colonia en los últimos 28 días (`suma_28` de la colonia entre `suma_28` de la ciudad). Ordena a las colonias sin depender del nivel general.
- `posicion_ranking_1`: posición de la colonia en el ranking de la ciudad en D-1.

Recencia y más historia:

- `dias_desde_ultimo_robo`: días entre D y el último robo de la colonia hasta D-1 (`NaN` si nunca tuvo). Distingue a una colonia sin robos desde hace meses de otra con uno ayer.
- `suma_91` y `media_historica`: ventanas más largas que terminan en D-1, para el nivel base de la colonia.
- `prop_violencia_28` y `suma_tipo_<tipo>_28`: proporción con violencia y conteo por tipo en los últimos 28 días; el panel ya trae estas columnas.

Festivos y vecindad ya no están en la lista de no viables: el SC-008 los agrega como variables ampliadas (sección siguiente). Siguen sin viabilidad los eventos (conciertos, partidos), que necesitan datos nuevos.

## Variables ampliadas (SC-008, D26)

`columnas_variables(g, ampliadas=True)` agrega, después de las de D18 y antes de `pasos`, las de `pipeline/calendario.py` y `pipeline/vecindad.py`. El catálogo de D18 no cambia: sin `ampliadas` todo es igual que antes.

Calendario (sale de la fecha del periodo predicho, que se conoce de antemano; no usa conteos). Festivos de México: 1 de enero, primer lunes de febrero, tercer lunes de marzo, 1 de mayo, 16 de septiembre, tercer lunes de noviembre y 25 de diciembre.

- `dia`: `fin_de_semana`, `quincena` (día 15 y último día del mes), `festivo`, `vispera_festivo` y `semana_del_mes` (1 a 5).
- `semana`: `festivos_en_semana`, `quincenas_en_semana` y `semana_del_mes` (la del lunes).

Vecindad (con origen t-h como las demás): `vec_suma_<w>` es la suma de los conteos de las `K_VECINOS = 5` colonias más cercanas (distancia haversine entre sus puntos) en los w periodos que terminan en el origen, con las mismas ventanas que `suma_<w>`; `sin_vecinos` vale 1 si la colonia no tiene vecinos conocidos (su suma vale 0). Sin historia suficiente queda `NaN`, igual que `suma_<w>`.

Pruebas de no-fuga: cambiar los conteos de los vecinos después del origen no altera `vec_suma_<w>` (día y semana, h = 1 y 3); el calendario no cambia si cambian los conteos.

**Estado:** las funciones y el catálogo existen y están probados; las coordenadas las lee `pipeline_ml` de la vista `v_colonia_vecindad` que crea la migración `0008` (L6), y la comparación con y sin variables ampliadas entra al reporte de cada grupo cuando esa lectura exista. Un candidato las usa solo si D21 lo respalda con esa comparación.

## Variables de memoria larga (SC-011, D30)

`variables.columnas_largas(g)` y `variables.agregar_largas(...)`; solo las ven los modelos (`modelos.columnas_modelo`), el catálogo de D18 no cambia. Todas parten del conteo desplazado `h` periodos (origen t-h), así que ni D ni lo posterior entran; el promedio del mismo día de la semana se desplaza `h-1` más, como los rezagos.

| Variable | Definición |
|---|---|
| `media_<w>` | Media de los w periodos que terminan en el origen (día: 28, 56, 91, 182, 365; semana: 4, 8, 13, 26, 52). Con historia parcial, media de lo que haya (mínimo 28 días o 4 semanas). |
| `ewm_<v>` | Promedio exponencial con vida media v (día: 7, 28, 91; semana: 2, 8, 26). |
| `tasa_exp` | Media de todo el historial hasta el origen (la tasa propia de la colonia). |
| `desde_ultimo` | Periodos desde el último con robo (tope 365 días o 52 semanas; sin robo previo, el tope). |
| `ratio_corto_largo` | `ewm` corto sobre `ewm` largo. |
| `mismo_dia_8` (solo día) | Promedio del mismo día de la semana en las últimas 8 semanas (los que existan). |

Pruebas: `tests/test_variables.py` (la fila de D no cambia al alterar el origen y lo posterior, h = 1 y 3; la media es el promedio de los w periodos previos). Evidencia: `reporte_experimentos_*.md` y `reporte_confirmacion_*.md`.

## Riesgo abierto: retraso de captura

Las variables usan `fecha_hecho`. Si un robo se registra días después, en producción el conteo de D-1 podría estar incompleto cuando se predice, y el entrenamiento ve conteos ya completos. Con los datos de Fiscalía no se puede medir: `creado_en` es la fecha de carga, no la de captura original. Conviene revisarlo cuando haya cargas incrementales.
