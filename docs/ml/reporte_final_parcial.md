# Reporte final

Resultado en la prueba (2026) del modelo oficial contra el baseline y el azar, tras reentrenarlo con 2020 a 2025. Generado con `python -m pipeline.predecir`; un apartado por granularidad y por grupo de horizonte.

## Día

Versión `dia-527ad602f676` (id 87, `POISSON_GLM`), `es_activa` = false. Entrenada con 2020 a 2025; evaluada una vez en enero a agosto de 2026. Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82` (completo en `hiperparametros`). Parámetros: `{"alpha": 0.001}`.

Regla D21 en validación: cumple (11 de 12 meses ganados; promedio de Recall@K 0.182 contra 0.160 del mejor baseline).

### Resultados en la prueba (2026)

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | Umbral | PR-AUC |
|---|---|---|---|---|---|---|---|---|---|
| POISSON | 0.087 | 0.153 | 0.137 | 0.123 | 0.247 | 0.086 | 0.135 | 0.0418 | 0.072 |
| ALEATORIO | 0.010 | 0.018 | 0.022 | 0.020 | 0.053 | 0.019 | 0.036 | 0.0075 | 0.018 |
| MEDIA_MOVIL | 0.075 | 0.132 | 0.115 | 0.101 | 0.210 | 0.073 | 0.110 | 0.1429 | 0.049 |

Promedio de Recall@K, validación (2025) contra prueba (2026):

| Modelo | Validación | Prueba |
|---|---|---|
| POISSON | 0.182 | 0.157 |
| ALEATORIO | 0.029 | 0.028 |
| MEDIA_MOVIL | 0.160 | 0.134 |

### Comparación por mes

Promedio de Recall@10, @20 y @50.

| Mes | POISSON | ALEATORIO | MEDIA_MOVIL |
|---|---|---|---|
| 2026-01 | 0.133 | 0.037 | 0.105 |
| 2026-02 | 0.171 | 0.020 | 0.144 |
| 2026-03 | 0.171 | 0.021 | 0.147 |
| 2026-04 | 0.172 | 0.029 | 0.159 |
| 2026-05 | 0.140 | 0.032 | 0.102 |
| 2026-06 | 0.160 | 0.031 | 0.131 |
| 2026-07 | 0.151 | 0.029 | 0.116 |
| 2026-08 | 0.161 | 0.026 | 0.165 |

### Comparación por trimestre

| Trimestre | POISSON | ALEATORIO | MEDIA_MOVIL |
|---|---|---|---|
| 2026-T1 | 0.158 | 0.026 | 0.132 |
| 2026-T2 | 0.157 | 0.031 | 0.131 |
| 2026-T3 | 0.156 | 0.027 | 0.140 |

### Limitaciones

- **Subregistro:** los datos son denuncias a la Fiscalía; los robos que no se denuncian no aparecen, y la tasa de denuncia cambia entre colonias y con el tiempo. El índice es una prioridad relativa, no una probabilidad ni una medida del delito real.
- **Sin hora:** `fecha_hecho` solo trae el día. No se puede predecir por turno ni por hora, y el día es la unidad más fina.
- **Sin cartografía validada:** no hay polígonos validados de colonias; el mapa es de puntos y las colonias se normalizaron por nombre. 16,747 de 56,625 registros (29.6 %) no tienen colonia (`SIN_COLONIA`) y quedan fuera del modelo.
- **Etiqueta:** en `dia`, «la colonia tuvo al menos 1 robo» (D17): el 20 % superior no distingue colonias con tan pocos robos por día.
- **Umbral de F1:** se eligió en validación con el modelo entrenado con 2020 a 2024 y se aplicó sin cambios al reentrenado con 2020 a 2025.
- **Datos hasta 2026-08-31:** la Fiscalía cargó hasta esa fecha; hay 2 registros de encuesta de prueba posteriores que no se usan (D13).
- **La prueba se midió una sola vez** (2026-01-01 a 2026-08-31); con ella no se eligió ni se ajustó nada.

## Día · grupo de 2 a 7 pasos

Versión `dia2-7-320b7f5f` (id 88, `POISSON_GLM`), `es_activa` = false. Entrenada con 2020 a 2025; evaluada una vez en enero a agosto de 2026. Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82` (completo en `hiperparametros`). Parámetros: `{"alpha": 0.001}`.

Regla D21 en validación: cumple (11 de 12 meses ganados; promedio de Recall@K 0.181 contra 0.157 del mejor baseline).

### Resultados en la prueba (2026)

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | Umbral | PR-AUC |
|---|---|---|---|---|---|---|---|---|---|
| POISSON | 0.087 | 0.153 | 0.135 | 0.120 | 0.244 | 0.085 | 0.134 | 0.0416 | 0.072 |
| ALEATORIO | 0.010 | 0.018 | 0.022 | 0.020 | 0.053 | 0.019 | 0.036 | 0.0075 | 0.018 |
| MEDIA_MOVIL | 0.075 | 0.130 | 0.112 | 0.098 | 0.205 | 0.071 | 0.106 | 0.1429 | 0.048 |

Promedio de Recall@K, validación (2025) contra prueba (2026):

| Modelo | Validación | Prueba |
|---|---|---|
| POISSON | 0.181 | 0.155 |
| ALEATORIO | 0.029 | 0.028 |
| MEDIA_MOVIL | 0.157 | 0.130 |

### Comparación por mes

Promedio de Recall@10, @20 y @50.

| Mes | POISSON | ALEATORIO | MEDIA_MOVIL |
|---|---|---|---|
| 2026-01 | 0.127 | 0.037 | 0.102 |
| 2026-02 | 0.170 | 0.020 | 0.141 |
| 2026-03 | 0.171 | 0.021 | 0.143 |
| 2026-04 | 0.167 | 0.029 | 0.154 |
| 2026-05 | 0.138 | 0.032 | 0.108 |
| 2026-06 | 0.157 | 0.031 | 0.124 |
| 2026-07 | 0.152 | 0.029 | 0.111 |
| 2026-08 | 0.162 | 0.026 | 0.163 |

### Comparación por trimestre

| Trimestre | POISSON | ALEATORIO | MEDIA_MOVIL |
|---|---|---|---|
| 2026-T1 | 0.156 | 0.026 | 0.128 |
| 2026-T2 | 0.154 | 0.031 | 0.128 |
| 2026-T3 | 0.157 | 0.027 | 0.137 |

### Limitaciones

- **Subregistro:** los datos son denuncias a la Fiscalía; los robos que no se denuncian no aparecen, y la tasa de denuncia cambia entre colonias y con el tiempo. El índice es una prioridad relativa, no una probabilidad ni una medida del delito real.
- **Sin hora:** `fecha_hecho` solo trae el día. No se puede predecir por turno ni por hora, y el día es la unidad más fina.
- **Sin cartografía validada:** no hay polígonos validados de colonias; el mapa es de puntos y las colonias se normalizaron por nombre. 16,747 de 56,625 registros (29.6 %) no tienen colonia (`SIN_COLONIA`) y quedan fuera del modelo.
- **Etiqueta:** en `dia`, «la colonia tuvo al menos 1 robo» (D17): el 20 % superior no distingue colonias con tan pocos robos por día.
- **Umbral de F1:** se eligió en validación con el modelo entrenado con 2020 a 2024 y se aplicó sin cambios al reentrenado con 2020 a 2025.
- **Datos hasta 2026-08-31:** la Fiscalía cargó hasta esa fecha; hay 2 registros de encuesta de prueba posteriores que no se usan (D13).
- **La prueba se midió una sola vez** (2026-01-01 a 2026-08-31); con ella no se eligió ni se ajustó nada.

## Día · grupo de 8 a 14 pasos

Versión `dia8-14-36654450` (id 89, `REGRESION_LOGISTICA`), `es_activa` = false. Entrenada con 2020 a 2025; evaluada una vez en enero a agosto de 2026. Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82` (completo en `hiperparametros`). Parámetros: `{"C": 0.1}`.

Regla D21 en validación: cumple (11 de 12 meses ganados; promedio de Recall@K 0.179 contra 0.157 del mejor baseline).

### Resultados en la prueba (2026)

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | Umbral | PR-AUC |
|---|---|---|---|---|---|---|---|---|---|
| ALEATORIO | 0.010 | 0.018 | 0.022 | 0.020 | 0.053 | 0.019 | 0.036 | 0.0075 | 0.018 |
| LOGISTICA | 0.086 | 0.151 | 0.137 | 0.122 | 0.246 | 0.086 | 0.136 | 0.0497 | 0.072 |
| MEDIA_MOVIL | 0.076 | 0.131 | 0.113 | 0.098 | 0.205 | 0.071 | 0.105 | 0.1429 | 0.047 |

Promedio de Recall@K, validación (2025) contra prueba (2026):

| Modelo | Validación | Prueba |
|---|---|---|
| ALEATORIO | 0.029 | 0.028 |
| LOGISTICA | 0.179 | 0.156 |
| MEDIA_MOVIL | 0.157 | 0.131 |

### Comparación por mes

Promedio de Recall@10, @20 y @50.

| Mes | ALEATORIO | LOGISTICA | MEDIA_MOVIL |
|---|---|---|---|
| 2026-01 | 0.037 | 0.131 | 0.104 |
| 2026-02 | 0.020 | 0.175 | 0.144 |
| 2026-03 | 0.021 | 0.171 | 0.144 |
| 2026-04 | 0.029 | 0.167 | 0.157 |
| 2026-05 | 0.032 | 0.140 | 0.112 |
| 2026-06 | 0.031 | 0.157 | 0.117 |
| 2026-07 | 0.029 | 0.153 | 0.117 |
| 2026-08 | 0.026 | 0.160 | 0.155 |

### Comparación por trimestre

| Trimestre | ALEATORIO | LOGISTICA | MEDIA_MOVIL |
|---|---|---|---|
| 2026-T1 | 0.026 | 0.159 | 0.130 |
| 2026-T2 | 0.031 | 0.154 | 0.129 |
| 2026-T3 | 0.027 | 0.156 | 0.136 |

### Limitaciones

- **Subregistro:** los datos son denuncias a la Fiscalía; los robos que no se denuncian no aparecen, y la tasa de denuncia cambia entre colonias y con el tiempo. El índice es una prioridad relativa, no una probabilidad ni una medida del delito real.
- **Sin hora:** `fecha_hecho` solo trae el día. No se puede predecir por turno ni por hora, y el día es la unidad más fina.
- **Sin cartografía validada:** no hay polígonos validados de colonias; el mapa es de puntos y las colonias se normalizaron por nombre. 16,747 de 56,625 registros (29.6 %) no tienen colonia (`SIN_COLONIA`) y quedan fuera del modelo.
- **Etiqueta:** en `dia`, «la colonia tuvo al menos 1 robo» (D17): el 20 % superior no distingue colonias con tan pocos robos por día.
- **Umbral de F1:** se eligió en validación con el modelo entrenado con 2020 a 2024 y se aplicó sin cambios al reentrenado con 2020 a 2025.
- **Datos hasta 2026-08-31:** la Fiscalía cargó hasta esa fecha; hay 2 registros de encuesta de prueba posteriores que no se usan (D13).
- **La prueba se midió una sola vez** (2026-01-01 a 2026-08-31); con ella no se eligió ni se ajustó nada.

## Día · grupo de 15 a 28 pasos

Versión `dia15-28-f43b4150` (id 90, `POISSON_GLM`), `es_activa` = false. Entrenada con 2020 a 2025; evaluada una vez en enero a agosto de 2026. Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82` (completo en `hiperparametros`). Parámetros: `{"alpha": 0.001}`.

Regla D21 en validación: cumple (11 de 12 meses ganados; promedio de Recall@K 0.178 contra 0.155 del mejor baseline).

### Resultados en la prueba (2026)

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | Umbral | PR-AUC |
|---|---|---|---|---|---|---|---|---|---|
| POISSON | 0.083 | 0.145 | 0.137 | 0.122 | 0.242 | 0.085 | 0.135 | 0.0440 | 0.071 |
| ALEATORIO | 0.010 | 0.018 | 0.022 | 0.020 | 0.053 | 0.019 | 0.036 | 0.0075 | 0.018 |
| MEDIA_MOVIL | 0.077 | 0.135 | 0.118 | 0.103 | 0.205 | 0.072 | 0.112 | 0.1429 | 0.047 |

Promedio de Recall@K, validación (2025) contra prueba (2026):

| Modelo | Validación | Prueba |
|---|---|---|
| POISSON | 0.178 | 0.154 |
| ALEATORIO | 0.029 | 0.028 |
| MEDIA_MOVIL | 0.155 | 0.133 |

### Comparación por mes

Promedio de Recall@10, @20 y @50.

| Mes | POISSON | ALEATORIO | MEDIA_MOVIL |
|---|---|---|---|
| 2026-01 | 0.133 | 0.037 | 0.114 |
| 2026-02 | 0.174 | 0.020 | 0.149 |
| 2026-03 | 0.172 | 0.021 | 0.147 |
| 2026-04 | 0.162 | 0.029 | 0.155 |
| 2026-05 | 0.132 | 0.032 | 0.114 |
| 2026-06 | 0.152 | 0.031 | 0.119 |
| 2026-07 | 0.155 | 0.029 | 0.129 |
| 2026-08 | 0.153 | 0.026 | 0.141 |

### Comparación por trimestre

| Trimestre | POISSON | ALEATORIO | MEDIA_MOVIL |
|---|---|---|---|
| 2026-T1 | 0.159 | 0.026 | 0.136 |
| 2026-T2 | 0.149 | 0.031 | 0.129 |
| 2026-T3 | 0.154 | 0.027 | 0.135 |

### Limitaciones

- **Subregistro:** los datos son denuncias a la Fiscalía; los robos que no se denuncian no aparecen, y la tasa de denuncia cambia entre colonias y con el tiempo. El índice es una prioridad relativa, no una probabilidad ni una medida del delito real.
- **Sin hora:** `fecha_hecho` solo trae el día. No se puede predecir por turno ni por hora, y el día es la unidad más fina.
- **Sin cartografía validada:** no hay polígonos validados de colonias; el mapa es de puntos y las colonias se normalizaron por nombre. 16,747 de 56,625 registros (29.6 %) no tienen colonia (`SIN_COLONIA`) y quedan fuera del modelo.
- **Etiqueta:** en `dia`, «la colonia tuvo al menos 1 robo» (D17): el 20 % superior no distingue colonias con tan pocos robos por día.
- **Umbral de F1:** se eligió en validación con el modelo entrenado con 2020 a 2024 y se aplicó sin cambios al reentrenado con 2020 a 2025.
- **Datos hasta 2026-08-31:** la Fiscalía cargó hasta esa fecha; hay 2 registros de encuesta de prueba posteriores que no se usan (D13).
- **La prueba se midió una sola vez** (2026-01-01 a 2026-08-31); con ella no se eligió ni se ajustó nada.

## Día · grupo de 29 a 70 pasos

Versión `dia29-70-52584cd3` (id 91, `POISSON_GLM`), `es_activa` = false. Entrenada con 2020 a 2025; evaluada una vez en enero a agosto de 2026. Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82` (completo en `hiperparametros`). Parámetros: `{"alpha": 0.001}`.

Regla D21 en validación: cumple (12 de 12 meses ganados; promedio de Recall@K 0.173 contra 0.152 del mejor baseline).

### Resultados en la prueba (2026)

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | Umbral | PR-AUC |
|---|---|---|---|---|---|---|---|---|---|
| POISSON | 0.082 | 0.145 | 0.137 | 0.121 | 0.242 | 0.085 | 0.136 | 0.0438 | 0.070 |
| ALEATORIO | 0.010 | 0.018 | 0.022 | 0.020 | 0.053 | 0.019 | 0.036 | 0.0075 | 0.018 |
| MEDIA_MOVIL | 0.074 | 0.130 | 0.115 | 0.100 | 0.200 | 0.070 | 0.109 | 0.1429 | 0.045 |

Promedio de Recall@K, validación (2025) contra prueba (2026):

| Modelo | Validación | Prueba |
|---|---|---|
| POISSON | 0.173 | 0.153 |
| ALEATORIO | 0.029 | 0.028 |
| MEDIA_MOVIL | 0.152 | 0.130 |

### Comparación por mes

Promedio de Recall@10, @20 y @50.

| Mes | POISSON | ALEATORIO | MEDIA_MOVIL |
|---|---|---|---|
| 2026-01 | 0.136 | 0.037 | 0.112 |
| 2026-02 | 0.176 | 0.020 | 0.149 |
| 2026-03 | 0.172 | 0.021 | 0.140 |
| 2026-04 | 0.156 | 0.029 | 0.139 |
| 2026-05 | 0.129 | 0.032 | 0.114 |
| 2026-06 | 0.157 | 0.031 | 0.131 |
| 2026-07 | 0.153 | 0.029 | 0.122 |
| 2026-08 | 0.150 | 0.026 | 0.133 |

### Comparación por trimestre

| Trimestre | POISSON | ALEATORIO | MEDIA_MOVIL |
|---|---|---|---|
| 2026-T1 | 0.161 | 0.026 | 0.133 |
| 2026-T2 | 0.147 | 0.031 | 0.128 |
| 2026-T3 | 0.151 | 0.027 | 0.128 |

### Limitaciones

- **Subregistro:** los datos son denuncias a la Fiscalía; los robos que no se denuncian no aparecen, y la tasa de denuncia cambia entre colonias y con el tiempo. El índice es una prioridad relativa, no una probabilidad ni una medida del delito real.
- **Sin hora:** `fecha_hecho` solo trae el día. No se puede predecir por turno ni por hora, y el día es la unidad más fina.
- **Sin cartografía validada:** no hay polígonos validados de colonias; el mapa es de puntos y las colonias se normalizaron por nombre. 16,747 de 56,625 registros (29.6 %) no tienen colonia (`SIN_COLONIA`) y quedan fuera del modelo.
- **Etiqueta:** en `dia`, «la colonia tuvo al menos 1 robo» (D17): el 20 % superior no distingue colonias con tan pocos robos por día.
- **Umbral de F1:** se eligió en validación con el modelo entrenado con 2020 a 2024 y se aplicó sin cambios al reentrenado con 2020 a 2025.
- **Datos hasta 2026-08-31:** la Fiscalía cargó hasta esa fecha; hay 2 registros de encuesta de prueba posteriores que no se usan (D13).
- **La prueba se midió una sola vez** (2026-01-01 a 2026-08-31); con ella no se eligió ni se ajustó nada.
