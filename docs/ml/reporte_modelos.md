# Reporte de modelos

Baselines y candidatos (`POISSON`, `HGB` y `LOGISTICA`) en validación, con el protocolo de `protocolo_validacion.md`, la rejilla y las opciones de `plan_modelos.md` y la regla D21 de `decisiones.md`. Generado con `python -m pipeline.modelos`; un apartado por granularidad.

## Día

Validación 2025; entrenamiento 2020 a 2024 sin las filas sin historia; la prueba de 2026 no se toca. Semilla 42. Corte de datos 2026-08-31; hash del dataset `b0dbf769ef3b`.

### Comparación por K

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | PR-AUC | Entrenamiento (s) |
|---|---|---|---|---|---|---|---|---|---|
| MEDIA_MOVIL | 0.083 | 0.125 | 0.139 | 0.106 | 0.254 | 0.078 | 0.120 | 0.051 | — |
| MISMO_DIA_SEMANA | 0.059 | 0.090 | 0.098 | 0.076 | 0.184 | 0.057 | 0.088 | 0.031 | — |
| ALEATORIO | 0.011 | 0.017 | 0.021 | 0.016 | 0.052 | 0.017 | 0.034 | 0.017 | — |
| POISSON | 0.078 | 0.118 | 0.126 | 0.096 | 0.225 | 0.070 | 0.111 | 0.050 | 4.0 |
| HGB | 0.078 | 0.119 | 0.124 | 0.095 | 0.227 | 0.070 | 0.111 | 0.051 | 36.9 |
| LOGISTICA | 0.078 | 0.120 | 0.125 | 0.096 | 0.226 | 0.070 | 0.111 | 0.051 | 3.7 |

### Comparación por mes

Promedio de Recall@10, @20 y @50 de cada mes (la medida de D21).

| Mes | MEDIA_MOVIL | MISMO_DIA_SEMANA | ALEATORIO | POISSON | HGB | LOGISTICA |
|---|---|---|---|---|---|---|
| 2025-01 | 0.238 | 0.177 | 0.032 | 0.235 | 0.238 | 0.235 |
| 2025-02 | 0.279 | 0.206 | 0.040 | 0.225 | 0.230 | 0.225 |
| 2025-03 | 0.278 | 0.209 | 0.028 | 0.244 | 0.241 | 0.242 |
| 2025-04 | 0.090 | 0.070 | 0.033 | 0.094 | 0.095 | 0.093 |
| 2025-05 | 0.134 | 0.077 | 0.021 | 0.113 | 0.111 | 0.115 |
| 2025-06 | 0.139 | 0.109 | 0.032 | 0.119 | 0.116 | 0.120 |
| 2025-07 | 0.134 | 0.099 | 0.026 | 0.114 | 0.113 | 0.113 |
| 2025-08 | 0.111 | 0.082 | 0.020 | 0.105 | 0.108 | 0.106 |
| 2025-09 | 0.135 | 0.091 | 0.030 | 0.127 | 0.125 | 0.127 |
| 2025-10 | 0.104 | 0.074 | 0.031 | 0.093 | 0.092 | 0.092 |
| 2025-11 | 0.107 | 0.083 | 0.018 | 0.108 | 0.102 | 0.109 |
| 2025-12 | 0.162 | 0.097 | 0.026 | 0.143 | 0.148 | 0.143 |

### Regla de selección (D21)

- **POISSON:** No cumple la regla: promedio de Recall@K 0.143 contra 0.159 del mejor baseline (MEDIA_MOVIL), y gana en 2 de 12 meses.
- **HGB:** No cumple la regla: promedio de Recall@K 0.143 contra 0.159 del mejor baseline (MEDIA_MOVIL), y gana en 1 de 12 meses.
- **LOGISTICA:** No cumple la regla: promedio de Recall@K 0.143 contra 0.159 del mejor baseline (MEDIA_MOVIL), y gana en 2 de 12 meses.

**Ningún candidato cumple: el baseline sigue como modelo oficial.**

### Importancia de variables (permutación en validación)

Para `LOGISTICA`, el candidato de mayor promedio: caída del promedio de Recall@K al barajar cada variable (5 repeticiones).

| Variable | Caída media | Desviación |
|---|---|---|
| suma_14 | 0.1087 | 0.0010 |
| dia_semana | 0.0022 | 0.0007 |
| rezago_28 | 0.0016 | 0.0004 |
| mes | 0.0005 | 0.0016 |
| suma_7 | 0.0003 | 0.0003 |
| rezago_14 | 0.0002 | 0.0000 |
| dia_mes | -0.0001 | 0.0005 |
| rezago_1 | -0.0004 | 0.0000 |
| rezago_7 | -0.0006 | 0.0003 |

### Búsqueda de hiperparámetros

**POISSON** (5 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"alpha": 0.001} | 0.1429 | 4.0 |
| {"alpha": 0.01} | 0.1427 | 4.0 |
| {"alpha": 0.0001} | 0.1410 | 4.0 |
| {"alpha": 0.1} | 0.1345 | 2.7 |
| {"alpha": 1.0} | 0.1325 | 2.3 |

**HGB** (16 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": "balanced"} | 0.1430 | 36.9 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": "balanced"} | 0.1429 | 35.7 |
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": "balanced"} | 0.1429 | 17.7 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": "balanced"} | 0.1426 | 21.3 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": "balanced"} | 0.1426 | 25.3 |
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": null} | 0.1424 | 14.1 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": "balanced"} | 0.1423 | 24.6 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": null} | 0.1422 | 28.4 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": "balanced"} | 0.1419 | 48.6 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": null} | 0.1418 | 24.5 |
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": null} | 0.1417 | 32.3 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": "balanced"} | 0.1411 | 61.8 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": null} | 0.1410 | 26.7 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": null} | 0.1410 | 10.5 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": null} | 0.1408 | 77.5 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": null} | 0.1393 | 46.9 |

**LOGISTICA** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"C": 0.01} | 0.1430 | 3.7 |
| {"C": 0.1} | 0.1425 | 4.6 |
| {"C": 1.0} | 0.1425 | 4.3 |
| {"C": 10.0} | 0.1425 | 4.2 |

## Semana

Validación 2025; entrenamiento 2020 a 2024 sin las filas sin historia; la prueba de 2026 no se toca. Semilla 42. Corte de datos 2026-08-31; hash del dataset `414dcce69d3a`.

### Comparación por K

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | PR-AUC | Entrenamiento (s) |
|---|---|---|---|---|---|---|---|---|---|
| MEDIA_MOVIL_4 | 0.089 | 0.474 | 0.149 | 0.421 | 0.271 | 0.327 | 0.296 | 0.202 | — |
| MEDIA_MOVIL_8 | 0.098 | 0.531 | 0.163 | 0.451 | 0.301 | 0.351 | 0.314 | 0.234 | — |
| ALEATORIO | 0.008 | 0.069 | 0.017 | 0.079 | 0.042 | 0.082 | 0.157 | 0.085 | — |
| POISSON | 0.088 | 0.476 | 0.149 | 0.418 | 0.276 | 0.329 | 0.292 | 0.227 | 2.3 |
| HGB | 0.089 | 0.483 | 0.150 | 0.422 | 0.275 | 0.330 | 0.298 | 0.237 | 4.2 |
| LOGISTICA | 0.089 | 0.477 | 0.149 | 0.419 | 0.276 | 0.330 | 0.296 | 0.239 | 1.6 |

### Comparación por mes

Promedio de Recall@10, @20 y @50 de cada mes (la medida de D21).

| Mes | MEDIA_MOVIL_4 | MEDIA_MOVIL_8 | ALEATORIO | POISSON | HGB | LOGISTICA |
|---|---|---|---|---|---|---|
| 2025-01 | 0.303 | 0.382 | 0.000 | 0.318 | 0.300 | 0.309 |
| 2025-02 | 0.288 | 0.298 | 0.013 | 0.291 | 0.296 | 0.291 |
| 2025-03 | 0.364 | 0.400 | 0.022 | 0.367 | 0.369 | 0.363 |
| 2025-04 | 0.120 | 0.091 | 0.015 | 0.127 | 0.122 | 0.125 |
| 2025-05 | 0.151 | 0.160 | 0.026 | 0.155 | 0.151 | 0.157 |
| 2025-06 | 0.106 | 0.122 | 0.023 | 0.106 | 0.108 | 0.106 |
| 2025-07 | 0.138 | 0.159 | 0.041 | 0.133 | 0.138 | 0.131 |
| 2025-08 | 0.094 | 0.113 | 0.034 | 0.096 | 0.099 | 0.100 |
| 2025-09 | 0.100 | 0.110 | 0.025 | 0.099 | 0.101 | 0.099 |
| 2025-10 | 0.119 | 0.134 | 0.029 | 0.115 | 0.120 | 0.120 |
| 2025-11 | 0.098 | 0.105 | 0.020 | 0.097 | 0.097 | 0.097 |
| 2025-12 | 0.148 | 0.165 | 0.018 | 0.143 | 0.149 | 0.147 |

### Regla de selección (D21)

- **POISSON:** No cumple la regla: promedio de Recall@K 0.171 contra 0.188 del mejor baseline (MEDIA_MOVIL_8), y gana en 1 de 12 meses.
- **HGB:** No cumple la regla: promedio de Recall@K 0.172 contra 0.188 del mejor baseline (MEDIA_MOVIL_8), y gana en 1 de 12 meses.
- **LOGISTICA:** No cumple la regla: promedio de Recall@K 0.171 contra 0.188 del mejor baseline (MEDIA_MOVIL_8), y gana en 1 de 12 meses.

**Ningún candidato cumple: el baseline sigue como modelo oficial.**

### Importancia de variables (permutación en validación)

Para `HGB`, el candidato de mayor promedio: caída del promedio de Recall@K al barajar cada variable (5 repeticiones).

| Variable | Caída media | Desviación |
|---|---|---|
| suma_4 | 0.1396 | 0.0021 |
| mes | 0.0029 | 0.0014 |
| semana_iso | 0.0024 | 0.0011 |
| rezago_1 | 0.0012 | 0.0003 |
| suma_2 | 0.0007 | 0.0002 |
| rezago_4 | 0.0006 | 0.0005 |
| rezago_2 | -0.0003 | 0.0001 |

### Búsqueda de hiperparámetros

**POISSON** (5 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"alpha": 0.001} | 0.1712 | 2.3 |
| {"alpha": 0.01} | 0.1711 | 2.0 |
| {"alpha": 0.0001} | 0.1704 | 1.9 |
| {"alpha": 0.1} | 0.1680 | 2.0 |
| {"alpha": 1.0} | 0.1673 | 0.8 |

**HGB** (16 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": "balanced"} | 0.1716 | 4.2 |
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": null} | 0.1687 | 3.9 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": "balanced"} | 0.1685 | 7.2 |
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": "balanced"} | 0.1675 | 27.9 |
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": null} | 0.1667 | 31.4 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": null} | 0.1662 | 5.0 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": "balanced"} | 0.1661 | 8.0 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": "balanced"} | 0.1660 | 15.1 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": null} | 0.1658 | 2.9 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": null} | 0.1650 | 15.6 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": null} | 0.1648 | 49.3 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": "balanced"} | 0.1646 | 45.1 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": null} | 0.1628 | 189.7 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": "balanced"} | 0.1617 | 14.6 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": null} | 0.1580 | 274.4 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": "balanced"} | 0.1568 | 51.3 |

**LOGISTICA** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"C": 0.01} | 0.1711 | 1.6 |
| {"C": 0.1} | 0.1705 | 0.7 |
| {"C": 1.0} | 0.1705 | 0.9 |
| {"C": 10.0} | 0.1705 | 1.0 |
