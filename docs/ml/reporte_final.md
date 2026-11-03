# Reporte final

Resultado en la prueba (2026) del modelo oficial contra el baseline y el azar, tras reentrenarlo con 2020 a 2025. Generado con `python -m pipeline.predecir`; un apartado por granularidad.

## Día

Versión `dia-3c1aeb46b9be` (id 34, `BASELINE_PROMEDIO`), `es_activa` = false. Entrenada con 2020 a 2025; evaluada una vez en enero a agosto de 2026. Corte de datos 2026-08-31; hash del dataset `6f9efdd3f42a` (completo en `hiperparametros`). Parámetros: `{}`.

El modelo oficial es el baseline: ningún candidato cumplió la regla D21 en validación.

### Resultados en la prueba (2026)

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | Umbral | PR-AUC |
|---|---|---|---|---|---|---|---|---|---|
| ALEATORIO | 0.009 | 0.017 | 0.022 | 0.020 | 0.052 | 0.019 | 0.035 | 0.0054 | 0.018 |
| MEDIA_MOVIL | 0.075 | 0.132 | 0.115 | 0.101 | 0.209 | 0.073 | 0.110 | 0.1429 | 0.048 |

Promedio de Recall@K, validación (2025) contra prueba (2026):

| Modelo | Validación | Prueba |
|---|---|---|
| ALEATORIO | 0.028 | 0.028 |
| MEDIA_MOVIL | 0.159 | 0.133 |

### Comparación por mes

Promedio de Recall@10, @20 y @50.

| Mes | ALEATORIO | MEDIA_MOVIL |
|---|---|---|
| 2026-01 | 0.037 | 0.105 |
| 2026-02 | 0.020 | 0.143 |
| 2026-03 | 0.021 | 0.147 |
| 2026-04 | 0.029 | 0.159 |
| 2026-05 | 0.031 | 0.102 |
| 2026-06 | 0.030 | 0.131 |
| 2026-07 | 0.028 | 0.116 |
| 2026-08 | 0.026 | 0.165 |

### Comparación por trimestre

| Trimestre | ALEATORIO | MEDIA_MOVIL |
|---|---|---|
| 2026-T1 | 0.026 | 0.131 |
| 2026-T2 | 0.030 | 0.130 |
| 2026-T3 | 0.027 | 0.140 |

### Limitaciones

- **Subregistro:** los datos son denuncias a la Fiscalía; los robos que no se denuncian no aparecen, y la tasa de denuncia cambia entre colonias y con el tiempo. El índice es una prioridad relativa, no una probabilidad ni una medida del delito real.
- **Sin hora:** `fecha_hecho` solo trae el día. No se puede predecir por turno ni por hora, y el día es la unidad más fina.
- **Sin cartografía validada:** no hay polígonos validados de colonias; el mapa es de puntos y las colonias se normalizaron por nombre. 16,747 de 56,623 registros (29.6 %) no tienen colonia (`SIN_COLONIA`) y quedan fuera del modelo.
- **Etiqueta:** en `dia`, «la colonia tuvo al menos 1 robo» (D17): el 20 % superior no distingue colonias con tan pocos robos por día.
- **Umbral de F1:** se eligió en validación con el modelo entrenado con 2020 a 2024 y se aplicó sin cambios al reentrenado con 2020 a 2025.
- **Datos hasta 2026-08-31:** la Fiscalía cargó hasta esa fecha; hay 2 registros de encuesta de prueba posteriores que no se usan (D13).
- **La prueba se midió una sola vez** (2026-01-01 a 2026-08-31); con ella no se eligió ni se ajustó nada.

## Semana

Versión `semana-cb03d89c11cf` (id 35, `BASELINE_PROMEDIO`), `es_activa` = false. Entrenada con 2020 a 2025; evaluada una vez en enero a agosto de 2026. Corte de datos 2026-08-31; hash del dataset `9dc87a36ba36` (completo en `hiperparametros`). Parámetros: `{}`.

El modelo oficial es el baseline: ningún candidato cumplió la regla D21 en validación.

### Resultados en la prueba (2026)

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | Umbral | PR-AUC |
|---|---|---|---|---|---|---|---|---|---|
| ALEATORIO | 0.017 | 0.129 | 0.025 | 0.104 | 0.055 | 0.091 | 0.170 | 0.0067 | 0.094 |
| MEDIA_MOVIL_8 | 0.082 | 0.577 | 0.128 | 0.472 | 0.226 | 0.355 | 0.303 | 0.3750 | 0.235 |

Promedio de Recall@K, validación (2025) contra prueba (2026):

| Modelo | Validación | Prueba |
|---|---|---|
| ALEATORIO | 0.022 | 0.032 |
| MEDIA_MOVIL_8 | 0.188 | 0.145 |

### Comparación por mes

Promedio de Recall@10, @20 y @50.

| Mes | ALEATORIO | MEDIA_MOVIL_8 |
|---|---|---|
| 2026-01 | 0.036 | 0.100 |
| 2026-02 | 0.025 | 0.168 |
| 2026-03 | 0.031 | 0.165 |
| 2026-04 | 0.035 | 0.162 |
| 2026-05 | 0.040 | 0.118 |
| 2026-06 | 0.036 | 0.165 |
| 2026-07 | 0.032 | 0.144 |
| 2026-08 | 0.023 | 0.130 |

### Comparación por trimestre

| Trimestre | ALEATORIO | MEDIA_MOVIL_8 |
|---|---|---|
| 2026-T1 | 0.031 | 0.146 |
| 2026-T2 | 0.037 | 0.150 |
| 2026-T3 | 0.028 | 0.137 |

### Limitaciones

- **Subregistro:** los datos son denuncias a la Fiscalía; los robos que no se denuncian no aparecen, y la tasa de denuncia cambia entre colonias y con el tiempo. El índice es una prioridad relativa, no una probabilidad ni una medida del delito real.
- **Sin hora:** `fecha_hecho` solo trae el día. No se puede predecir por turno ni por hora, y el día es la unidad más fina.
- **Sin cartografía validada:** no hay polígonos validados de colonias; el mapa es de puntos y las colonias se normalizaron por nombre. 16,747 de 56,623 registros (29.6 %) no tienen colonia (`SIN_COLONIA`) y quedan fuera del modelo.
- **Etiqueta:** en `semana`, el 20 % superior entre las colonias con al menos 1 robo (D16, D17).
- **Umbral de F1:** se eligió en validación con el modelo entrenado con 2020 a 2024 y se aplicó sin cambios al reentrenado con 2020 a 2025.
- **Datos hasta 2026-08-31:** la Fiscalía cargó hasta esa fecha; hay 2 registros de encuesta de prueba posteriores que no se usan (D13).
- **La prueba se midió una sola vez** (2026-01-01 a 2026-08-31); con ella no se eligió ni se ajustó nada.
- **Semanas de frontera (D20):** la semana del 2025-12-29 es de validación e incluye 4 días de enero de 2026; la del 2024-12-30, 5 días de enero de 2025.
