# Reporte de modelos

Estado: **plan con pruebas escritas (fallan hasta implementar `modelos.py`); todavía no se entrenó nada.** Los resultados (secciones 9 y 10) se llenan cuando se apruebe la rejilla y se corra. La regla de selección es la D21 de `decisiones.md` y no se modifica.

## 1. Qué se compara

| Modelo | Qué predice | Puntaje para ordenar las colonias |
|---|---|---|
| `POISSON` (`PoissonRegressor`) | El conteo de robos del periodo (`robos`): del día en `dia`, de la semana en `semana`. | La tasa esperada de robos. |
| `HGB` (`HistGradientBoostingClassifier`) | La etiqueta (D17): 1 si la colonia tuvo robo (día) o está en el 20 % superior entre las colonias con robo (semana). | La probabilidad de ser positiva. |
| Baselines | (sin entrenar) | Media móvil de 28 días o de 4 y 8 semanas; mismo día de la semana (día); aleatorio como referencia. |

Se entrenan y evalúan por separado para `dia` y `semana`, con el mismo código.

## 2. Datos y variables

- **Entrenamiento:** 2020-01-01 a 2024-12-31, sin los primeros 28 días de cada colonia (D18): **1,750,427 filas diarias**, de las que 27,065 (1.55 %) son positivas. En semana, 257 semanas y alrededor de 7 % de positivos.
- **Evaluación:** solo validación 2025, con `evaluar.py`, igual que los baselines. La prueba 2026 no se toca.
- **Columnas que recibe un modelo:** únicamente las variables de D18 (`columnas_variables`). Nunca `robos`, `etiqueta`, `periodo` ni `id_colonia` de D. Una prueba cambia por completo `robos` y `etiqueta` de los periodos evaluados y comprueba que el puntaje no cambia.
- **Calendario:** `dia_semana` y `mes` son categorías, no números. `POISSON` los pasa por codificación one-hot y escala el resto; `HGB` los trata como categóricas nativas.
- **Semilla fija** (`config.SEMILLA`) en todos los estimadores, y **sin parada temprana** en `HGB`: la que trae por defecto separa un 10 % de filas al azar, mezclaría fechas y haría que `max_iter` no cuente.
- **Se guardan** los parámetros, la semilla, las columnas, el periodo de entrenamiento y el tiempo de entrenamiento de cada ajuste. Un ajuste de `HGB` con 100 iteraciones tarda unos 13 a 20 s en el entrenamiento diario.

## 3. Desbalance de clases en `HGB` (decisión pendiente)

Solo ~1.6 % de las filas diarias y ~7 % de las semanales son positivas. Lo que se evalúa es el orden de las colonias (Recall@K), no la probabilidad en sí, así que la calibración no importa. Opciones:

| Opción | Cómo funciona | A favor | En contra |
|---|---|---|---|
| A. Sin ajuste | El modelo ve las clases tal cual. | Simple; las probabilidades quedan calibradas. | La pérdida la dominan los negativos: puede aprender poco de la clase rara. |
| B. `class_weight="balanced"` | Cada positiva pesa como `n / (2·positivos)`: unas 32 veces más en día y unas 7 en semana. | Nativo en `HGB`; empuja al modelo a separar los positivos. | Las probabilidades dejan de estar calibradas (no nos afecta) y puede ajustar ruido de la clase rara. |
| C. Pesos a medida (por ejemplo, la raíz del cociente) | Un peso intermedio entre A y B. | Un punto medio. | Es otro parámetro que afinar y que justificar. |
| D. Submuestrear los negativos (1 a 10, o 1 a 20) | Se entrena con todos los positivos y una fracción de los negativos. | Entrena mucho más rápido. | Tira del 90 al 95 % de los datos, sube la varianza y cambia las probabilidades. Con 1.75 millones de filas no hace falta. |
| E. Mover el umbral | No cambia el entrenamiento. | — | No afecta al ranking; el umbral de F1 ya se elige en validación (D19). |

**Recomendación: A y B, y que `class_weight` sea un parámetro de la rejilla** (`None` o `"balanced"`). Se elige por Recall@K en validación y no se submuestrea nada. `POISSON` no tiene este problema: trata los ceros (98.4 % de las filas diarias) de forma natural con su propia pérdida.

## 4. ¿Una regresión logística como tercer candidato? Sí, pero no es indispensable

- **A favor:** entrena en segundos, con solo 7 a 9 variables es interpretable (cada coeficiente dice cuánto pesa una variable), y es una referencia lineal para la misma etiqueta que `HGB`. Si `HGB` no la supera, la no linealidad no aporta.
- **En contra:** necesita el mismo one-hot y escalado, y suma un candidato más a la regla D21. Con más candidatos aumenta la probabilidad de que alguno la pase por casualidad; el requisito de ganar 8 de 12 meses lo frena en parte pero no del todo.
- **Mi recomendación:** agregarla con una rejilla de 4 valores (`C` de 0.01 a 10). Si no la quieres, no hay que escribir nada más. La tabla `version_modelo` ya admite `REGRESION_LOGISTICA` y `POISSON_GLM`, pero **no `HGB`**: antes de guardar predicciones hará falta una migración de Alembic que amplíe esa restricción.

## 5. Rejilla propuesta (a aprobar antes de correr)

| Candidato | Parámetro | Valores | Combinaciones |
|---|---|---|---|
| `POISSON` | `alpha` (penalización L2) | 0.0001, 0.001, 0.01, 0.1, 1.0 | 5 |
| `HGB` | `learning_rate` | 0.05, 0.1 | |
| | `max_leaf_nodes` | 15, 31 | |
| | `max_iter` | 100, 300 | |
| | `class_weight` | `None`, `"balanced"` | 16 |
| Regresión logística (si se aprueba) | `C` | 0.01, 0.1, 1, 10 | 4 |

**Total: 21 combinaciones por granularidad (25 con la logística).** Fijos: `min_samples_leaf = 200` y `l2_regularization = 0` en `HGB`; `max_iter = 500` en `POISSON`; semilla, categorías y sin parada temprana. Estimación de tiempo en día: 16 ajustes de `HGB` entre 5 y 15 minutos; en semana, segundos.

- **Cómo se elige dentro de cada candidato:** la combinación con mayor promedio de Recall@K (K = 10, 20 y 50) en validación. En empate, la más simple (menos iteraciones o hojas, más penalización).
- **Sesgo conocido:** la validación sirve para afinar y para aplicar D21, así que sus resultados son algo optimistas, más con 21 combinaciones. La medición sin sesgo es la prueba de 2026, que se mide una sola vez al final. Por eso el reporte muestra **todas** las combinaciones y no solo la ganadora.

## 6. Regla de selección (D21, sin cambios)

Un candidato avanza solo si, en validación, mejora el promedio de Recall@10, @20 y @50 respecto del mejor baseline **y** gana en al menos 8 de los 12 meses. Si ninguno cumple, el baseline sigue como modelo oficial. Está implementada en `evaluar.cumple_regla` con pruebas: 8 meses ganados pasan; 7 no, aunque el promedio sea mayor; 10 meses sin mejorar el promedio no pasan; un empate no cuenta como mes ganado; el aleatorio nunca es el mejor baseline.

Un detalle que D21 no dice: si más de un candidato la cumple, avanza el de mayor promedio. Si lo prefieres de otra forma, dímelo antes de correr.

## 7. Importancia de variables

Por permutación en validación, para el candidato con mayor promedio de Recall@K (cumpla o no la regla): se baraja una variable a la vez entre todas las filas de validación (5 repeticiones, semilla fija) y se mide cuánto cae el promedio de Recall@K. Una variable que el modelo ignora cae exactamente 0. Si dos variables están muy relacionadas (`suma_7` y `suma_14`), se reparten la importancia.

## 8. Pruebas escritas (fallan hoy)

- `tests/test_modelos.py`: cada candidato supera al aleatorio con datos sintéticos (día y semana); la misma semilla da el mismo resultado; ningún modelo recibe columnas de D o posteriores (y el puntaje no cambia si se altera `robos` y `etiqueta` de D); entrena sin las filas sin historia y guarda tiempo, parámetros y semilla; los estimadores llevan la semilla y sin parada temprana; la rejilla tiene 5 y 16 combinaciones y cada una crea un estimador; la búsqueda solo usa validación; la importancia por permutación detecta la variable que usa el modelo y es reproducible.
- `tests/test_evaluar.py`: la regla D21 con los casos de arriba.
- `tests/test_reporte.py`: la sección de modelos trae la comparación por K y por mes, la regla, la importancia y la búsqueda.

## 9. Comparación de baseline y candidatos (pendiente)

Se llena al correr. Tabla por K (Recall y Precision a K = 10, 20 y 50, F1, PR-AUC, tiempo de entrenamiento) y tabla por mes (promedio de Recall@K, una columna por modelo), para `dia` y `semana`.

## 10. Veredicto y importancia (pendiente)

Qué candidato cumple D21, cuántos meses gana y la importancia por permutación del mejor.
