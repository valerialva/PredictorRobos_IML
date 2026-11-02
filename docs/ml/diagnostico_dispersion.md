# Diagnóstico de dispersión

Generado con `python -m pipeline.diagnostico`. Un apartado por granularidad.

## Día

Panel: 2,369,255 filas = 973 colonias x 2435 periodos. Corte de datos 2026-08-31; hash del dataset `b0dbf769ef3b`.

| Medida | Valor |
|---|---|
| Robos por día en la ciudad, promedio (mediana) | 16.4 (15) |
| Colonias con al menos 1 robo en un día típico, promedio (mediana) | 15.7 (15) de 973, el 1.6 % |
| Filas del panel con conteo cero | 98.39 % |
| Positivos por día (promedio) | 15.5 |
| Tasa de positivos con la regla (20 % superior entre las colonias con robo) | 1.60 % |
| Días en que el corte del 20 % realmente se aplica | 54 de 2435 (2.2 %) |
| Corte más alto | 4 robos |

Por año:

| Año | Tasa de positivos | Días con el corte aplicado |
|---|---|---|
| 2020 | 2.30 % | 1 de 366 |
| 2021 | 1.77 % | 2 de 365 |
| 2022 | 1.38 % | 9 de 365 |
| 2023 | 1.13 % | 13 de 365 |
| 2024 | 1.16 % | 18 de 366 |
| 2025 | 1.72 % | 7 de 365 |
| 2026 | 1.79 % | 4 de 243 |

El corte «se aplica» cuando el percentil 80 de los conteos del día, calculado solo entre las colonias con al
menos 1 robo, es 2 o más: deja fuera a colonias que sí tuvieron robo. Si es 1, todas las colonias con robo son positivas.

## Semana (ISO, de lunes a domingo)

Panel: 337,631 filas = 973 colonias x 347 periodos. Corte de datos 2026-08-31; hash del dataset `414dcce69d3a`.

| Medida | Valor |
|---|---|
| Robos por semana en la ciudad, promedio (mediana) | 114.5 (112) |
| Colonias con al menos 1 robo en una semana típica, promedio (mediana) | 93.9 (95) de 973, el 9.6 % |
| Filas del panel con conteo cero | 90.35 % |
| Positivos por semana (promedio) | 74.2 |
| Tasa de positivos con la regla (20 % superior entre las colonias con robo) | 7.63 % |
| Semanas en que el corte del 20 % realmente se aplica | 115 de 347 (33.1 %) |
| Corte más alto | 2 robos |

Por año:

| Año | Tasa de positivos | Semanas con el corte aplicado |
|---|---|---|
| 2020 | 11.43 % | 10 de 52 |
| 2021 | 10.82 % | 1 de 52 |
| 2022 | 8.12 % | 5 de 52 |
| 2023 | 2.77 % | 39 de 52 |
| 2024 | 3.09 % | 38 de 53 |
| 2025 | 8.52 % | 15 de 52 |
| 2026 | 9.31 % | 7 de 34 |

El corte «se aplica» cuando el percentil 80 de los conteos de la semana, calculado solo entre las colonias con al
menos 1 robo, es 2 o más: deja fuera a colonias que sí tuvieron robo. Si es 1, todas las colonias con robo son positivas.
