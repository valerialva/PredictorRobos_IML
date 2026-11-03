# Protocolo de validación

Cómo se separan los datos y cómo se mide un baseline o un modelo. Estado: **plan con pruebas escritas (fallan hasta implementar `baseline.py` y `evaluar.py`)**. Sustituye las 3 ventanas al final de la serie de D12 (ver D19 en `decisiones.md`). Falta decidir cómo desempatar (sección 4).

## 1. Periodos

| Conjunto | Fechas | Para qué |
|---|---|---|
| Entrenamiento | 2020-01-01 a 2024-12-31 | Ajustar modelos |
| Validación | 2025-01-01 a 2025-12-31 | Elegir modelo, umbral de F1 y parámetros |
| Prueba | 2026-01-01 a 2026-08-31 | Medición final, una sola vez |

- **Los periodos no se traslapan** y van en orden: todo el entrenamiento es anterior a la validación y esta a la prueba. Una prueba lo comprueba con los límites de fechas.
- **El periodo de prueba no se toca en este paso.** `evaluar(..., conjunto="prueba")` falla con un error, y una prueba comprueba que a ningún candidato le llega una fila de 2026. Por eso aquí tampoco se mide nada de 2026, ni siquiera cuántos periodos tienen positivos.
- **Semana:** un periodo semanal pertenece a un conjunto solo si todos sus 7 días caen dentro. Las semanas que cruzan un 31 de diciembre no van a ningún conjunto: la del 2024-12-30 y la del 2025-12-29.
- **Filas por conjunto**, con el corte de datos 2026-08-31:

| | Entrenamiento | Validación | Prueba | Descartadas |
|---|---|---|---|---|
| Días | 1,827 | 365 | 243 | 0 |
| Semanas | 260 | 51 | 34 | 2 |

- Del entrenamiento diario se pierden además los primeros 28 días por falta de historia (D18): quedan 1,799 días (desde 2020-01-29), y 256 semanas.

## 2. Baselines

| Baseline | Puntaje de la colonia en D | Aplica a |
|---|---|---|
| `media_movil` | Media de los conteos de los 28 días anteriores a D (4 semanas en semana). Hasta la ventana disponible; 0 sin historia. | día y semana |
| `mismo_dia_semana` | Media de los conteos en D-7, D-14, …, D-56 (el mismo día de la semana en las últimas 8 semanas). Hasta los disponibles; 0 sin historia. | día |
| `aleatorio` | Un número al azar por colonia y periodo, con semilla fija (`config.SEMILLA`) derivada también de la fecha del periodo. Es la referencia: cualquier método útil debe superarlo. | día y semana |

- Ninguno usa datos de D ni posteriores: los dos promedios se construyen solo con conteos desplazados, y el aleatorio depende de la semilla y de la fecha, no de los datos. Una prueba cambia o borra D y todo lo posterior y comprueba que los puntajes hasta D no cambian.
- El orden aleatorio de un periodo no depende de los demás periodos: agregar o quitar fechas no lo altera.
- **Semana, por confirmar:** «el mismo día de la semana» no existe en un panel semanal. Propongo `promedio_8_semanas` (media de las 8 semanas anteriores); no está en las pruebas hasta que lo apruebes.
- `version_modelo.nombre_algoritmo` solo admite `BASELINE_PROMEDIO` entre los baselines. Los dos promedios se guardarán con ese nombre y se distinguen por `version` y `hiperparametros`; el aleatorio es solo de referencia y no se guarda.

## 3. Evaluación

Cada día (o semana) se ordenan las colonias por puntaje, de mayor a menor, y se calcula para K = 10, 20 y 50:

- **Recall@K:** positivos dentro de las K primeras colonias entre el total de positivos del periodo.
- **Precision@K:** positivos dentro de las K primeras entre K.

**Promedio.** Se promedia por periodo (cada día o semana pesa igual) y se reporta también por mes (en semana, el mes del lunes). Un periodo sin positivos no tiene recall (0 entre 0), así que **queda excluido de todos los promedios**, de recall y de precision, para que ambos usen los mismos periodos. Cada reporte dice cuántos se excluyen.

| Periodos sin positivos | Entrenamiento | Validación | Prueba |
|---|---|---|---|
| Días | 0 de 1,827 | 0 de 365 | no se mide en este paso |
| Semanas | 0 de 260 | 0 de 51 | no se mide en este paso |

Con la etiqueta vigente (D17) todos los días de entrenamiento y validación tienen entre 1 y 42 positivos (media 15.2 y 16.8), así que hoy no se excluye ninguno.

**F1.** Necesita una decisión binaria, así que se usa un umbral sobre el puntaje: «positiva si puntaje ≥ umbral». El umbral se elige **en validación**, como el que maximiza el F1 con todas las filas de validación juntas, y se aplica **sin cambios** a la prueba. F1 = 2·P·R / (P + R) con la precisión y el recall de todas las filas juntas.

**PR-AUC global.** Área bajo la curva precisión-recall con todas las filas del conjunto juntas (precisión media). Los puntajes iguales los trata como un solo escalón, así que no depende del desempate.

## 4. Desempatar puntajes iguales (decisión pendiente)

Con la media móvil, los puntajes se repiten mucho: la mayoría de las colonias tiene 0 o pocos robos en 28 días. Con el baseline `media_movil` en validación, **el empate cruza el corte de K en casi todos los periodos**:

| K | Días con empate en el corte | Tamaño típico del grupo empatado | Semanas con empate en el corte |
|---|---|---|---|
| 10 | 316 de 365 (87 %) | 6 colonias | 46 de 51 (90 %) |
| 20 | 336 de 365 (92 %) | 13 | 49 de 51 (96 %) |
| 50 | 354 de 365 (97 %) | 34 | 48 de 51 (94 %) |

Cómo se desempata cambia Recall@K y Precision@K de forma visible. Opciones:

| Opción | Cómo funciona | A favor | En contra |
|---|---|---|---|
| A. Azar con semilla fija (por periodo) | Dentro de cada grupo empatado, el orden sale de la semilla y de la fecha. | Es un ranking real que se puede mostrar. Reproducible. | Mete ruido: una semilla distinta da otras métricas. |
| B. Orden fijo por `id_colonia` | Gana la colonia de id menor. | Determinista, sin semilla. | Sesgo sistemático: favorece siempre a las mismas colonias y el resultado depende de cómo se numeraron. |
| C. Criterio estable de respaldo | El empate se rompe con otro dato del pasado (por ejemplo, la media de 91 días o el total histórico). | Un ranking con sentido, sin ruido. | Ya no es el baseline puro: lo mezcla con otra variable, y habría que decidir cuál. |
| D. Entran todos los empatados | Si el empate cruza el corte, se incluyen todos y el K efectivo crece. | Sin arbitrariedad. | K deja de ser fijo: el recall se infla y la precisión se diluye, y los métodos no se comparan con el mismo K. |
| E. Valor esperado del azar | Se calculan las métricas promediando todos los desempates posibles: con un grupo de m colonias, p positivas y s lugares libres, aciertos esperados = s·p/m. | Exacto, sin semilla ni ruido, y equivale a la media de infinitos desempates al azar. | No produce una lista concreta de colonias, solo las métricas; para mostrar un ranking hay que usar A. |

Mi recomendación: **E para medir** (métricas exactas y comparables) y **A para mostrar** un ranking (con la semilla fija). Hasta que elijas, las pruebas de métricas usan puntajes sin empates.

## 5. Pruebas escritas (fallan hoy)

- `tests/test_evaluar.py`: periodos por conjunto y sin traslape (día y semana, con las 2 semanas descartadas); un día con 3 positivos y K = 2 (recall 2/3, precision 1); varios K; promedio por día con exclusión de los días sin positivos; resumen por mes; umbral que maximiza el F1 (caso con resultado conocido, F1 = 6/7) y su aplicación a otros datos; PR-AUC con valor conocido; ninguna fila de 2026 llega a un candidato; `evaluar` se niega a usar la prueba.
- `tests/test_baseline.py`: media móvil, promedio del mismo día de la semana calculado a mano, aleatorio reproducible y sin empates dentro de un periodo, cambia con la semilla; ninguno de los baselines usa datos de D ni posteriores (se cambia o borra D y lo posterior).

## 6. Pendientes

- Elegir el desempate (sección 4) y el baseline semanal equivalente al del mismo día de la semana.
- Implementar `baseline.py` y `evaluar.py`; correr el protocolo en validación para los tres baselines.
- La prueba (2026) se mide una sola vez, al final, con el modelo y el umbral ya elegidos en validación.
