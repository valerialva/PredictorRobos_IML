# Diagnóstico de dispersión

Generado con `python -m pipeline.diagnostico`. Un apartado por granularidad.

## Día

Panel: 2,369,255 filas = 973 colonias x 2435 periodos. Corte de datos 2026-08-31; hash del dataset `b0dbf769ef3b`.

| Medida | Valor |
|---|---|
| Robos por día en la ciudad, promedio (mediana) | 16.4 (15) |
| Colonias con al menos 1 robo en un día típico, promedio (mediana) | 15.7 (15) de 973, el 1.6 % |
| Filas del panel con conteo cero | 98.39 % |
| Positivos por día (promedio) | 15.7 |
| Tasa de positivos con la regla (20 % superior y al menos 1 robo) | 1.61 % |
| Días en que el corte del 20 % realmente se aplica | 0 de 2435 (0.0 %) |
| Corte más alto | 0 robos |

Por año:

| Año | Tasa de positivos | Días con el corte aplicado |
|---|---|---|
| 2020 | 2.31 % | 0 de 366 |
| 2021 | 1.78 % | 0 de 365 |
| 2022 | 1.39 % | 0 de 365 |
| 2023 | 1.16 % | 0 de 365 |
| 2024 | 1.19 % | 0 de 366 |
| 2025 | 1.73 % | 0 de 365 |
| 2026 | 1.81 % | 0 de 243 |

El corte «se aplica» cuando el percentil 80 de los conteos del día es al menos 1. Si es 0, la regla se reduce
a «tiene al menos 1 robo» y todas las colonias con robo son positivas.

## Semana (ISO, de lunes a domingo)

Panel: 337,631 filas = 973 colonias x 347 periodos. Corte de datos 2026-08-31; hash del dataset `414dcce69d3a`.

| Medida | Valor |
|---|---|
| Robos por semana en la ciudad, promedio (mediana) | 114.5 (112) |
| Colonias con al menos 1 robo en una semana típica, promedio (mediana) | 93.9 (95) de 973, el 9.6 % |
| Filas del panel con conteo cero | 90.35 % |
| Positivos por semana (promedio) | 93.9 |
| Tasa de positivos con la regla (20 % superior y al menos 1 robo) | 9.65 % |
| Semanas en que el corte del 20 % realmente se aplica | 0 de 347 (0.0 %) |
| Corte más alto | 0 robos |

Por año:

| Año | Tasa de positivos | Semanas con el corte aplicado |
|---|---|---|
| 2020 | 13.79 % | 0 de 52 |
| 2021 | 10.98 % | 0 de 52 |
| 2022 | 8.67 % | 0 de 52 |
| 2023 | 6.43 % | 0 de 52 |
| 2024 | 6.76 % | 0 de 53 |
| 2025 | 10.45 % | 0 de 52 |
| 2026 | 10.97 % | 0 de 34 |

El corte «se aplica» cuando el percentil 80 de los conteos de la semana es al menos 1. Si es 0, la regla se reduce
a «tiene al menos 1 robo» y todas las colonias con robo son positivas.
