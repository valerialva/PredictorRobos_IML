# Reporte de modelos

Baselines y candidatos (`POISSON`, `HGB` y `LOGISTICA`) en validación, con el protocolo de `protocolo_validacion.md`, la rejilla y las opciones de `plan_modelos.md` y la regla D21 de `decisiones.md`. Generado con `python -m pipeline.modelos`; un apartado por granularidad y por grupo de horizonte.

## Día

Validación 2025; entrenamiento 2020 a 2024 sin las filas sin historia; la prueba de 2026 no se toca. Semilla 42. Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82`.

### Comparación por K

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | PR-AUC | Entrenamiento (s) |
|---|---|---|---|---|---|---|---|---|---|
| MEDIA_MOVIL | 0.084 | 0.126 | 0.140 | 0.106 | 0.255 | 0.078 | 0.120 | 0.051 | — |
| MISMO_DIA_SEMANA | 0.060 | 0.090 | 0.099 | 0.076 | 0.185 | 0.057 | 0.088 | 0.032 | — |
| ALEATORIO | 0.011 | 0.017 | 0.021 | 0.016 | 0.054 | 0.017 | 0.034 | 0.017 | — |
| POISSON | 0.094 | 0.144 | 0.154 | 0.117 | 0.298 | 0.091 | 0.141 | 0.073 | 8.1 |
| HGB | 0.097 | 0.145 | 0.156 | 0.118 | 0.284 | 0.087 | 0.137 | 0.071 | 38.8 |
| LOGISTICA | 0.092 | 0.141 | 0.155 | 0.117 | 0.292 | 0.090 | 0.139 | 0.073 | 6.3 |
| HGB_POISSON | 0.097 | 0.148 | 0.155 | 0.116 | 0.284 | 0.086 | 0.137 | 0.071 | 5.9 |

### Comparación por mes

Promedio de Recall@10, @20 y @50 de cada mes (la medida de D21).

| Mes | MEDIA_MOVIL | MISMO_DIA_SEMANA | ALEATORIO | POISSON | HGB | LOGISTICA | HGB_POISSON |
|---|---|---|---|---|---|---|---|
| 2025-01 | 0.238 | 0.177 | 0.034 | 0.296 | 0.307 | 0.293 | 0.299 |
| 2025-02 | 0.279 | 0.206 | 0.040 | 0.318 | 0.310 | 0.309 | 0.312 |
| 2025-03 | 0.278 | 0.209 | 0.028 | 0.310 | 0.310 | 0.310 | 0.307 |
| 2025-04 | 0.090 | 0.070 | 0.035 | 0.103 | 0.075 | 0.090 | 0.079 |
| 2025-05 | 0.135 | 0.078 | 0.022 | 0.126 | 0.107 | 0.120 | 0.102 |
| 2025-06 | 0.141 | 0.110 | 0.032 | 0.155 | 0.151 | 0.150 | 0.144 |
| 2025-07 | 0.135 | 0.099 | 0.025 | 0.149 | 0.148 | 0.151 | 0.144 |
| 2025-08 | 0.112 | 0.085 | 0.022 | 0.132 | 0.139 | 0.138 | 0.140 |
| 2025-09 | 0.136 | 0.091 | 0.031 | 0.153 | 0.153 | 0.154 | 0.151 |
| 2025-10 | 0.107 | 0.075 | 0.030 | 0.128 | 0.126 | 0.123 | 0.127 |
| 2025-11 | 0.108 | 0.085 | 0.019 | 0.147 | 0.161 | 0.151 | 0.169 |
| 2025-12 | 0.163 | 0.098 | 0.026 | 0.174 | 0.170 | 0.175 | 0.176 |

### Regla de selección (D21)

- **POISSON:** Cumple la regla: promedio de Recall@K 0.182 contra 0.160 del mejor baseline (MEDIA_MOVIL), y gana en 11 de 12 meses.
- **HGB:** Cumple la regla: promedio de Recall@K 0.179 contra 0.160 del mejor baseline (MEDIA_MOVIL), y gana en 10 de 12 meses.
- **LOGISTICA:** Cumple la regla: promedio de Recall@K 0.180 contra 0.160 del mejor baseline (MEDIA_MOVIL), y gana en 10 de 12 meses.
- **HGB_POISSON:** Cumple la regla: promedio de Recall@K 0.179 contra 0.160 del mejor baseline (MEDIA_MOVIL), y gana en 10 de 12 meses.

**Avanza `POISSON`.**

### Importancia de variables (permutación en validación)

Para `POISSON`, el candidato de mayor promedio: caída del promedio de Recall@K al barajar cada variable (5 repeticiones).

| Variable | Caída media | Desviación |
|---|---|---|
| desde_ultimo | 0.0385 | 0.0029 |
| tasa_exp | 0.0367 | 0.0023 |
| dia_semana | 0.0042 | 0.0003 |
| media_56 | 0.0033 | 0.0005 |
| media_91 | 0.0021 | 0.0003 |
| media_28 | 0.0014 | 0.0008 |
| ewm_91 | 0.0011 | 0.0004 |
| rezago_28 | 0.0010 | 0.0002 |
| mes | 0.0009 | 0.0007 |
| ewm_28 | 0.0007 | 0.0002 |
| dia_mes | 0.0005 | 0.0004 |
| ratio_corto_largo | 0.0005 | 0.0007 |
| ewm_7 | 0.0004 | 0.0001 |
| mismo_dia_8 | 0.0003 | 0.0003 |
| media_182 | 0.0002 | 0.0003 |
| media_365 | 0.0002 | 0.0001 |
| suma_14 | 0.0000 | 0.0001 |
| rezago_14 | -0.0000 | 0.0002 |
| suma_7 | -0.0001 | 0.0001 |
| rezago_1 | -0.0001 | 0.0001 |
| rezago_7 | -0.0004 | 0.0002 |

### Búsqueda de hiperparámetros

**POISSON** (5 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"alpha": 0.001} | 0.1818 | 8.1 |
| {"alpha": 0.1} | 0.1813 | 5.9 |
| {"alpha": 0.0001} | 0.1805 | 7.6 |
| {"alpha": 1.0} | 0.1788 | 11.1 |
| {"alpha": 0.01} | 0.1785 | 8.3 |

**HGB** (16 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": null} | 0.1792 | 38.8 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": "balanced"} | 0.1790 | 12.6 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": "balanced"} | 0.1788 | 11.6 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": null} | 0.1786 | 54.4 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": "balanced"} | 0.1780 | 25.1 |
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": null} | 0.1779 | 16.2 |
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": null} | 0.1777 | 38.7 |
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": "balanced"} | 0.1774 | 20.7 |
| {"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": "balanced"} | 0.1771 | 43.7 |
| {"learning_rate": 0.05, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": "balanced"} | 0.1770 | 50.3 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": null} | 0.1767 | 9.2 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": null} | 0.1758 | 27.3 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": "balanced"} | 0.1752 | 17.5 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": "balanced"} | 0.1749 | 18.1 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": null} | 0.1738 | 17.3 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 300, "class_weight": null} | 0.1724 | 18.1 |

**LOGISTICA** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"C": 0.01} | 0.1796 | 6.3 |
| {"C": 1.0} | 0.1795 | 6.1 |
| {"C": 10.0} | 0.1795 | 5.3 |
| {"C": 0.1} | 0.1795 | 5.9 |

**HGB_POISSON** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100} | 0.1786 | 5.9 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100} | 0.1778 | 8.9 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 300} | 0.1756 | 14.5 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 300} | 0.1751 | 20.2 |

## Día · grupo de 2 a 7 pasos

Validación 2025; entrenamiento 2020 a 2024 sin las filas sin historia; la prueba de 2026 no se toca. Semilla 42. Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82`.

### Comparación por K

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | PR-AUC | Entrenamiento (s) |
|---|---|---|---|---|---|---|---|---|---|
| MEDIA_MOVIL | 0.083 | 0.126 | 0.136 | 0.104 | 0.252 | 0.077 | 0.117 | 0.050 | — |
| MISMO_DIA_SEMANA | 0.060 | 0.090 | 0.099 | 0.076 | 0.185 | 0.057 | 0.088 | 0.032 | — |
| ALEATORIO | 0.011 | 0.017 | 0.021 | 0.016 | 0.054 | 0.017 | 0.034 | 0.017 | — |
| POISSON | 0.094 | 0.144 | 0.154 | 0.118 | 0.294 | 0.090 | 0.140 | 0.073 | 16.6 |
| HGB | 0.095 | 0.143 | 0.153 | 0.115 | 0.282 | 0.086 | 0.136 | 0.071 | 44.8 |
| LOGISTICA | 0.094 | 0.143 | 0.156 | 0.119 | 0.292 | 0.090 | 0.139 | 0.072 | 17.7 |
| HGB_POISSON | 0.095 | 0.142 | 0.155 | 0.116 | 0.280 | 0.086 | 0.137 | 0.069 | 48.5 |

### Comparación por mes

Promedio de Recall@10, @20 y @50 de cada mes (la medida de D21).

| Mes | MEDIA_MOVIL | MISMO_DIA_SEMANA | ALEATORIO | POISSON | HGB | LOGISTICA | HGB_POISSON |
|---|---|---|---|---|---|---|---|
| 2025-01 | 0.226 | 0.177 | 0.034 | 0.297 | 0.291 | 0.295 | 0.293 |
| 2025-02 | 0.274 | 0.206 | 0.040 | 0.311 | 0.312 | 0.311 | 0.312 |
| 2025-03 | 0.279 | 0.209 | 0.028 | 0.307 | 0.308 | 0.308 | 0.306 |
| 2025-04 | 0.086 | 0.070 | 0.035 | 0.098 | 0.077 | 0.092 | 0.073 |
| 2025-05 | 0.136 | 0.078 | 0.022 | 0.124 | 0.094 | 0.119 | 0.093 |
| 2025-06 | 0.136 | 0.110 | 0.032 | 0.153 | 0.147 | 0.150 | 0.146 |
| 2025-07 | 0.130 | 0.099 | 0.025 | 0.149 | 0.149 | 0.149 | 0.151 |
| 2025-08 | 0.108 | 0.085 | 0.022 | 0.135 | 0.138 | 0.138 | 0.139 |
| 2025-09 | 0.133 | 0.091 | 0.031 | 0.154 | 0.152 | 0.153 | 0.152 |
| 2025-10 | 0.110 | 0.075 | 0.030 | 0.131 | 0.129 | 0.129 | 0.125 |
| 2025-11 | 0.113 | 0.085 | 0.019 | 0.144 | 0.161 | 0.155 | 0.161 |
| 2025-12 | 0.162 | 0.098 | 0.026 | 0.173 | 0.171 | 0.177 | 0.175 |

### Degradación por paso

Promedio de Recall@10, @20 y @50 en cada paso de muestra del grupo.

| Pasos | MEDIA_MOVIL | MISMO_DIA_SEMANA | ALEATORIO | POISSON | HGB | LOGISTICA | HGB_POISSON |
|---|---|---|---|---|---|---|---|
| 2 | 0.159 | 0.115 | 0.029 | 0.181 | 0.178 | 0.181 | 0.178 |
| 7 | 0.156 | 0.115 | 0.029 | 0.180 | 0.176 | 0.180 | 0.175 |

### Regla de selección (D21)

- **POISSON:** Cumple la regla: promedio de Recall@K 0.181 contra 0.157 del mejor baseline (MEDIA_MOVIL), y gana en 11 de 12 meses.
- **HGB:** Cumple la regla: promedio de Recall@K 0.177 contra 0.157 del mejor baseline (MEDIA_MOVIL), y gana en 10 de 12 meses.
- **LOGISTICA:** Cumple la regla: promedio de Recall@K 0.181 contra 0.157 del mejor baseline (MEDIA_MOVIL), y gana en 11 de 12 meses.
- **HGB_POISSON:** Cumple la regla: promedio de Recall@K 0.177 contra 0.157 del mejor baseline (MEDIA_MOVIL), y gana en 10 de 12 meses.

**Avanza `POISSON`.**

### Importancia de variables (permutación en validación)

Para `POISSON`, el candidato de mayor promedio: caída del promedio de Recall@K al barajar cada variable (5 repeticiones).

| Variable | Caída media | Desviación |
|---|---|---|
| desde_ultimo | 0.0410 | 0.0015 |
| tasa_exp | 0.0359 | 0.0013 |
| dia_semana | 0.0045 | 0.0013 |
| media_56 | 0.0031 | 0.0003 |
| media_91 | 0.0013 | 0.0004 |
| ewm_91 | 0.0006 | 0.0002 |
| ratio_corto_largo | 0.0004 | 0.0004 |
| mismo_dia_8 | 0.0003 | 0.0002 |
| media_28 | 0.0003 | 0.0002 |
| ewm_7 | 0.0002 | 0.0001 |
| rezago_1 | 0.0001 | 0.0000 |
| rezago_28 | 0.0000 | 0.0001 |
| rezago_14 | -0.0000 | 0.0000 |
| rezago_7 | -0.0001 | 0.0001 |
| media_365 | -0.0001 | 0.0005 |
| mes | -0.0001 | 0.0004 |
| pasos | -0.0001 | 0.0001 |
| suma_14 | -0.0001 | 0.0001 |
| dia_mes | -0.0001 | 0.0003 |
| ewm_28 | -0.0001 | 0.0002 |
| suma_7 | -0.0002 | 0.0001 |
| media_182 | -0.0004 | 0.0002 |

### Búsqueda de hiperparámetros

**POISSON** (5 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"alpha": 0.001} | 0.1807 | 16.6 |
| {"alpha": 0.0001} | 0.1799 | 22.6 |
| {"alpha": 0.1} | 0.1798 | 22.6 |
| {"alpha": 0.01} | 0.1793 | 13.1 |
| {"alpha": 1.0} | 0.1770 | 109.9 |

**HGB** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": "balanced"} | 0.1767 | 44.8 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": null} | 0.1766 | 32.4 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": "balanced"} | 0.1766 | 34.9 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": null} | 0.1765 | 50.8 |

**LOGISTICA** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"C": 0.1} | 0.1807 | 17.7 |
| {"C": 1.0} | 0.1807 | 20.8 |
| {"C": 10.0} | 0.1807 | 20.8 |
| {"C": 0.01} | 0.1804 | 13.8 |

**HGB_POISSON** (2 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100} | 0.1765 | 48.5 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100} | 0.1764 | 45.1 |

## Día · grupo de 8 a 14 pasos

Validación 2025; entrenamiento 2020 a 2024 sin las filas sin historia; la prueba de 2026 no se toca. Semilla 42. Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82`.

### Comparación por K

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | PR-AUC | Entrenamiento (s) |
|---|---|---|---|---|---|---|---|---|---|
| MEDIA_MOVIL | 0.082 | 0.126 | 0.137 | 0.104 | 0.252 | 0.077 | 0.116 | 0.049 | — |
| MISMO_DIA_SEMANA | 0.060 | 0.092 | 0.100 | 0.077 | 0.187 | 0.057 | 0.090 | 0.032 | — |
| ALEATORIO | 0.011 | 0.017 | 0.021 | 0.016 | 0.054 | 0.017 | 0.034 | 0.017 | — |
| POISSON | 0.096 | 0.145 | 0.153 | 0.117 | 0.289 | 0.089 | 0.138 | 0.070 | 14.0 |
| HGB | 0.094 | 0.140 | 0.152 | 0.114 | 0.280 | 0.086 | 0.135 | 0.070 | 120.8 |
| LOGISTICA | 0.094 | 0.142 | 0.155 | 0.118 | 0.288 | 0.089 | 0.138 | 0.071 | 20.8 |
| HGB_POISSON | 0.091 | 0.138 | 0.152 | 0.114 | 0.277 | 0.084 | 0.133 | 0.068 | 92.3 |

### Comparación por mes

Promedio de Recall@10, @20 y @50 de cada mes (la medida de D21).

| Mes | MEDIA_MOVIL | MISMO_DIA_SEMANA | ALEATORIO | POISSON | HGB | LOGISTICA | HGB_POISSON |
|---|---|---|---|---|---|---|---|
| 2025-01 | 0.234 | 0.189 | 0.034 | 0.298 | 0.292 | 0.295 | 0.294 |
| 2025-02 | 0.274 | 0.211 | 0.040 | 0.315 | 0.313 | 0.314 | 0.309 |
| 2025-03 | 0.287 | 0.205 | 0.028 | 0.306 | 0.307 | 0.305 | 0.309 |
| 2025-04 | 0.076 | 0.067 | 0.035 | 0.092 | 0.074 | 0.087 | 0.075 |
| 2025-05 | 0.135 | 0.071 | 0.022 | 0.122 | 0.084 | 0.109 | 0.090 |
| 2025-06 | 0.138 | 0.108 | 0.032 | 0.149 | 0.140 | 0.149 | 0.136 |
| 2025-07 | 0.126 | 0.094 | 0.025 | 0.149 | 0.147 | 0.149 | 0.138 |
| 2025-08 | 0.106 | 0.087 | 0.022 | 0.129 | 0.139 | 0.136 | 0.133 |
| 2025-09 | 0.128 | 0.093 | 0.031 | 0.149 | 0.148 | 0.153 | 0.145 |
| 2025-10 | 0.120 | 0.072 | 0.030 | 0.130 | 0.130 | 0.133 | 0.128 |
| 2025-11 | 0.104 | 0.086 | 0.019 | 0.144 | 0.160 | 0.152 | 0.154 |
| 2025-12 | 0.162 | 0.111 | 0.026 | 0.173 | 0.175 | 0.174 | 0.176 |

### Degradación por paso

Promedio de Recall@10, @20 y @50 en cada paso de muestra del grupo.

| Pasos | MEDIA_MOVIL | MISMO_DIA_SEMANA | ALEATORIO | POISSON | HGB | LOGISTICA | HGB_POISSON |
|---|---|---|---|---|---|---|---|
| 8 | 0.156 | 0.116 | 0.029 | 0.179 | 0.176 | 0.180 | 0.174 |
| 14 | 0.158 | 0.116 | 0.029 | 0.179 | 0.175 | 0.178 | 0.173 |

### Regla de selección (D21)

- **POISSON:** Cumple la regla: promedio de Recall@K 0.179 contra 0.157 del mejor baseline (MEDIA_MOVIL), y gana en 11 de 12 meses.
- **HGB:** Cumple la regla: promedio de Recall@K 0.175 contra 0.157 del mejor baseline (MEDIA_MOVIL), y gana en 10 de 12 meses.
- **LOGISTICA:** Cumple la regla: promedio de Recall@K 0.179 contra 0.157 del mejor baseline (MEDIA_MOVIL), y gana en 11 de 12 meses.
- **HGB_POISSON:** Cumple la regla: promedio de Recall@K 0.173 contra 0.157 del mejor baseline (MEDIA_MOVIL), y gana en 9 de 12 meses.

**Avanza `LOGISTICA`.**

### Importancia de variables (permutación en validación)

Para `LOGISTICA`, el candidato de mayor promedio: caída del promedio de Recall@K al barajar cada variable (5 repeticiones).

| Variable | Caída media | Desviación |
|---|---|---|
| desde_ultimo | 0.0423 | 0.0014 |
| tasa_exp | 0.0157 | 0.0009 |
| dia_semana | 0.0047 | 0.0011 |
| ewm_7 | 0.0019 | 0.0006 |
| media_56 | 0.0014 | 0.0004 |
| ratio_corto_largo | 0.0012 | 0.0003 |
| media_182 | 0.0011 | 0.0001 |
| media_91 | 0.0008 | 0.0004 |
| mes | 0.0003 | 0.0005 |
| suma_14 | 0.0002 | 0.0002 |
| rezago_1 | 0.0001 | 0.0000 |
| ewm_91 | 0.0001 | 0.0002 |
| media_28 | 0.0001 | 0.0000 |
| media_365 | 0.0000 | 0.0004 |
| rezago_28 | 0.0000 | 0.0000 |
| pasos | 0.0000 | 0.0001 |
| mismo_dia_8 | -0.0000 | 0.0000 |
| suma_7 | -0.0000 | 0.0000 |
| rezago_7 | -0.0000 | 0.0001 |
| dia_mes | -0.0001 | 0.0003 |
| rezago_14 | -0.0002 | 0.0001 |
| ewm_28 | -0.0003 | 0.0002 |

### Búsqueda de hiperparámetros

**POISSON** (5 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"alpha": 0.01} | 0.1790 | 14.0 |
| {"alpha": 0.001} | 0.1784 | 15.2 |
| {"alpha": 0.0001} | 0.1781 | 15.6 |
| {"alpha": 0.1} | 0.1777 | 10.2 |
| {"alpha": 1.0} | 0.1761 | 11.9 |

**HGB** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": "balanced"} | 0.1751 | 120.8 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": "balanced"} | 0.1747 | 41.9 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": null} | 0.1730 | 36.6 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": null} | 0.1725 | 51.7 |

**LOGISTICA** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"C": 0.1} | 0.1790 | 20.8 |
| {"C": 0.01} | 0.1789 | 17.5 |
| {"C": 1.0} | 0.1785 | 17.1 |
| {"C": 10.0} | 0.1784 | 17.7 |

**HGB_POISSON** (2 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100} | 0.1732 | 92.3 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100} | 0.1711 | 91.1 |

## Día · grupo de 15 a 28 pasos

Validación 2025; entrenamiento 2020 a 2024 sin las filas sin historia; la prueba de 2026 no se toca. Semilla 42. Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82`.

### Comparación por K

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | PR-AUC | Entrenamiento (s) |
|---|---|---|---|---|---|---|---|---|---|
| MEDIA_MOVIL | 0.081 | 0.125 | 0.139 | 0.105 | 0.246 | 0.075 | 0.118 | 0.048 | — |
| MISMO_DIA_SEMANA | 0.061 | 0.092 | 0.099 | 0.075 | 0.182 | 0.055 | 0.087 | 0.031 | — |
| ALEATORIO | 0.011 | 0.017 | 0.021 | 0.016 | 0.054 | 0.017 | 0.034 | 0.017 | — |
| POISSON | 0.094 | 0.143 | 0.153 | 0.116 | 0.289 | 0.089 | 0.137 | 0.070 | 14.9 |
| HGB | 0.094 | 0.141 | 0.153 | 0.115 | 0.275 | 0.084 | 0.133 | 0.068 | 39.6 |
| LOGISTICA | 0.094 | 0.142 | 0.153 | 0.116 | 0.285 | 0.087 | 0.136 | 0.069 | 15.0 |
| HGB_POISSON | 0.092 | 0.138 | 0.148 | 0.112 | 0.271 | 0.082 | 0.130 | 0.065 | 31.6 |

### Comparación por mes

Promedio de Recall@10, @20 y @50 de cada mes (la medida de D21).

| Mes | MEDIA_MOVIL | MISMO_DIA_SEMANA | ALEATORIO | POISSON | HGB | LOGISTICA | HGB_POISSON |
|---|---|---|---|---|---|---|---|
| 2025-01 | 0.247 | 0.196 | 0.034 | 0.302 | 0.305 | 0.305 | 0.293 |
| 2025-02 | 0.272 | 0.222 | 0.040 | 0.315 | 0.319 | 0.316 | 0.314 |
| 2025-03 | 0.279 | 0.197 | 0.028 | 0.306 | 0.310 | 0.308 | 0.316 |
| 2025-04 | 0.066 | 0.062 | 0.035 | 0.086 | 0.075 | 0.083 | 0.072 |
| 2025-05 | 0.122 | 0.065 | 0.022 | 0.105 | 0.072 | 0.088 | 0.074 |
| 2025-06 | 0.149 | 0.106 | 0.032 | 0.150 | 0.135 | 0.147 | 0.131 |
| 2025-07 | 0.130 | 0.094 | 0.025 | 0.155 | 0.143 | 0.151 | 0.135 |
| 2025-08 | 0.114 | 0.088 | 0.022 | 0.132 | 0.140 | 0.128 | 0.127 |
| 2025-09 | 0.119 | 0.089 | 0.031 | 0.150 | 0.148 | 0.150 | 0.144 |
| 2025-10 | 0.119 | 0.066 | 0.030 | 0.131 | 0.127 | 0.133 | 0.125 |
| 2025-11 | 0.108 | 0.086 | 0.019 | 0.151 | 0.159 | 0.155 | 0.156 |
| 2025-12 | 0.145 | 0.105 | 0.026 | 0.167 | 0.167 | 0.169 | 0.167 |

### Degradación por paso

Promedio de Recall@10, @20 y @50 en cada paso de muestra del grupo.

| Pasos | MEDIA_MOVIL | MISMO_DIA_SEMANA | ALEATORIO | POISSON | HGB | LOGISTICA | HGB_POISSON |
|---|---|---|---|---|---|---|---|
| 15 | 0.157 | 0.113 | 0.029 | 0.180 | 0.176 | 0.178 | 0.171 |
| 28 | 0.154 | 0.115 | 0.029 | 0.177 | 0.173 | 0.176 | 0.170 |

### Regla de selección (D21)

- **POISSON:** Cumple la regla: promedio de Recall@K 0.178 contra 0.155 del mejor baseline (MEDIA_MOVIL), y gana en 11 de 12 meses.
- **HGB:** Cumple la regla: promedio de Recall@K 0.174 contra 0.155 del mejor baseline (MEDIA_MOVIL), y gana en 10 de 12 meses.
- **LOGISTICA:** Cumple la regla: promedio de Recall@K 0.177 contra 0.155 del mejor baseline (MEDIA_MOVIL), y gana en 10 de 12 meses.
- **HGB_POISSON:** Cumple la regla: promedio de Recall@K 0.171 contra 0.155 del mejor baseline (MEDIA_MOVIL), y gana en 10 de 12 meses.

**Avanza `POISSON`.**

### Importancia de variables (permutación en validación)

Para `POISSON`, el candidato de mayor promedio: caída del promedio de Recall@K al barajar cada variable (5 repeticiones).

| Variable | Caída media | Desviación |
|---|---|---|
| desde_ultimo | 0.0420 | 0.0020 |
| tasa_exp | 0.0362 | 0.0018 |
| dia_semana | 0.0042 | 0.0010 |
| media_91 | 0.0023 | 0.0003 |
| media_56 | 0.0016 | 0.0004 |
| ewm_7 | 0.0010 | 0.0002 |
| ewm_91 | 0.0008 | 0.0005 |
| mismo_dia_8 | 0.0005 | 0.0001 |
| dia_mes | 0.0005 | 0.0001 |
| mes | 0.0004 | 0.0004 |
| media_365 | 0.0004 | 0.0003 |
| ewm_28 | 0.0004 | 0.0001 |
| media_28 | 0.0003 | 0.0001 |
| ratio_corto_largo | 0.0002 | 0.0005 |
| rezago_7 | 0.0002 | 0.0001 |
| pasos | 0.0002 | 0.0001 |
| suma_14 | 0.0001 | 0.0002 |
| media_182 | 0.0001 | 0.0002 |
| rezago_1 | 0.0001 | 0.0000 |
| rezago_28 | 0.0001 | 0.0000 |
| rezago_14 | -0.0000 | 0.0001 |
| suma_7 | -0.0001 | 0.0001 |

### Búsqueda de hiperparámetros

**POISSON** (5 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"alpha": 0.001} | 0.1785 | 14.9 |
| {"alpha": 0.01} | 0.1778 | 16.2 |
| {"alpha": 0.1} | 0.1772 | 8.3 |
| {"alpha": 0.0001} | 0.1768 | 16.4 |
| {"alpha": 1.0} | 0.1749 | 12.2 |

**HGB** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": "balanced"} | 0.1743 | 39.6 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": "balanced"} | 0.1720 | 47.6 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": null} | 0.1720 | 56.8 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": null} | 0.1716 | 38.6 |

**LOGISTICA** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"C": 0.01} | 0.1772 | 15.0 |
| {"C": 0.1} | 0.1770 | 12.9 |
| {"C": 1.0} | 0.1770 | 13.7 |
| {"C": 10.0} | 0.1770 | 14.2 |

**HGB_POISSON** (2 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100} | 0.1705 | 31.6 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100} | 0.1705 | 37.8 |

## Día · grupo de 29 a 70 pasos

Validación 2025; entrenamiento 2020 a 2024 sin las filas sin historia; la prueba de 2026 no se toca. Semilla 42. Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82`.

### Comparación por K

| Modelo | R@10 | P@10 | R@20 | P@20 | R@50 | P@50 | F1 | PR-AUC | Entrenamiento (s) |
|---|---|---|---|---|---|---|---|---|---|
| MEDIA_MOVIL | 0.082 | 0.123 | 0.135 | 0.101 | 0.238 | 0.073 | 0.112 | 0.046 | — |
| MISMO_DIA_SEMANA | 0.060 | 0.090 | 0.098 | 0.074 | 0.180 | 0.055 | 0.085 | 0.030 | — |
| ALEATORIO | 0.011 | 0.017 | 0.021 | 0.016 | 0.054 | 0.017 | 0.034 | 0.017 | — |
| POISSON | 0.092 | 0.137 | 0.148 | 0.112 | 0.280 | 0.085 | 0.132 | 0.067 | 15.6 |
| HGB | 0.093 | 0.137 | 0.148 | 0.111 | 0.264 | 0.080 | 0.129 | 0.064 | 84.5 |
| LOGISTICA | 0.090 | 0.135 | 0.149 | 0.113 | 0.275 | 0.084 | 0.131 | 0.066 | 15.7 |
| HGB_POISSON | 0.090 | 0.133 | 0.146 | 0.109 | 0.264 | 0.080 | 0.128 | 0.062 | 71.4 |

### Comparación por mes

Promedio de Recall@10, @20 y @50 de cada mes (la medida de D21).

| Mes | MEDIA_MOVIL | MISMO_DIA_SEMANA | ALEATORIO | POISSON | HGB | LOGISTICA | HGB_POISSON |
|---|---|---|---|---|---|---|---|
| 2025-01 | 0.264 | 0.214 | 0.034 | 0.307 | 0.312 | 0.309 | 0.303 |
| 2025-02 | 0.272 | 0.210 | 0.040 | 0.312 | 0.314 | 0.312 | 0.316 |
| 2025-03 | 0.258 | 0.200 | 0.028 | 0.305 | 0.308 | 0.303 | 0.301 |
| 2025-04 | 0.068 | 0.067 | 0.035 | 0.086 | 0.079 | 0.083 | 0.077 |
| 2025-05 | 0.078 | 0.048 | 0.022 | 0.081 | 0.063 | 0.072 | 0.061 |
| 2025-06 | 0.121 | 0.086 | 0.032 | 0.124 | 0.101 | 0.118 | 0.103 |
| 2025-07 | 0.138 | 0.082 | 0.025 | 0.142 | 0.124 | 0.138 | 0.127 |
| 2025-08 | 0.127 | 0.094 | 0.022 | 0.128 | 0.125 | 0.124 | 0.123 |
| 2025-09 | 0.128 | 0.094 | 0.031 | 0.153 | 0.149 | 0.152 | 0.151 |
| 2025-10 | 0.116 | 0.075 | 0.030 | 0.127 | 0.124 | 0.127 | 0.121 |
| 2025-11 | 0.123 | 0.090 | 0.019 | 0.153 | 0.160 | 0.156 | 0.157 |
| 2025-12 | 0.134 | 0.102 | 0.026 | 0.168 | 0.168 | 0.169 | 0.165 |

### Degradación por paso

Promedio de Recall@10, @20 y @50 en cada paso de muestra del grupo.

| Pasos | MEDIA_MOVIL | MISMO_DIA_SEMANA | ALEATORIO | POISSON | HGB | LOGISTICA | HGB_POISSON |
|---|---|---|---|---|---|---|---|
| 29 | 0.154 | 0.114 | 0.029 | 0.176 | 0.171 | 0.175 | 0.170 |
| 70 | 0.149 | 0.112 | 0.029 | 0.171 | 0.165 | 0.168 | 0.163 |

### Regla de selección (D21)

- **POISSON:** Cumple la regla: promedio de Recall@K 0.173 contra 0.152 del mejor baseline (MEDIA_MOVIL), y gana en 12 de 12 meses.
- **HGB:** Cumple la regla: promedio de Recall@K 0.168 contra 0.152 del mejor baseline (MEDIA_MOVIL), y gana en 8 de 12 meses.
- **LOGISTICA:** Cumple la regla: promedio de Recall@K 0.171 contra 0.152 del mejor baseline (MEDIA_MOVIL), y gana en 9 de 12 meses.
- **HGB_POISSON:** Cumple la regla: promedio de Recall@K 0.167 contra 0.152 del mejor baseline (MEDIA_MOVIL), y gana en 8 de 12 meses.

**Avanza `POISSON`.**

### Importancia de variables (permutación en validación)

Para `POISSON`, el candidato de mayor promedio: caída del promedio de Recall@K al barajar cada variable (5 repeticiones).

| Variable | Caída media | Desviación |
|---|---|---|
| desde_ultimo | 0.0412 | 0.0016 |
| tasa_exp | 0.0343 | 0.0014 |
| dia_semana | 0.0040 | 0.0011 |
| media_91 | 0.0019 | 0.0005 |
| media_28 | 0.0012 | 0.0002 |
| media_56 | 0.0010 | 0.0003 |
| ewm_91 | 0.0008 | 0.0004 |
| mismo_dia_8 | 0.0007 | 0.0002 |
| mes | 0.0004 | 0.0004 |
| ewm_7 | 0.0004 | 0.0003 |
| suma_7 | 0.0004 | 0.0001 |
| pasos | 0.0004 | 0.0002 |
| ewm_28 | 0.0004 | 0.0002 |
| suma_14 | 0.0004 | 0.0001 |
| media_182 | 0.0002 | 0.0004 |
| rezago_1 | 0.0002 | 0.0001 |
| dia_mes | 0.0001 | 0.0002 |
| rezago_28 | 0.0001 | 0.0001 |
| rezago_7 | 0.0001 | 0.0001 |
| ratio_corto_largo | 0.0001 | 0.0005 |
| rezago_14 | 0.0001 | 0.0000 |
| media_365 | -0.0003 | 0.0002 |

### Búsqueda de hiperparámetros

**POISSON** (5 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"alpha": 0.001} | 0.1732 | 15.6 |
| {"alpha": 0.01} | 0.1727 | 12.0 |
| {"alpha": 0.1} | 0.1718 | 8.1 |
| {"alpha": 0.0001} | 0.1718 | 13.8 |
| {"alpha": 1.0} | 0.1691 | 8.4 |

**HGB** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": "balanced"} | 0.1683 | 84.5 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": "balanced"} | 0.1679 | 61.9 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100, "class_weight": null} | 0.1666 | 41.1 |
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100, "class_weight": null} | 0.1648 | 80.9 |

**LOGISTICA** (4 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"C": 0.1} | 0.1715 | 15.7 |
| {"C": 1.0} | 0.1714 | 15.1 |
| {"C": 10.0} | 0.1714 | 14.0 |
| {"C": 0.01} | 0.1713 | 22.0 |

**HGB_POISSON** (2 combinaciones, la mejor primero)

| Parámetros | Promedio de Recall@K | Entrenamiento (s) |
|---|---|---|
| {"learning_rate": 0.1, "max_leaf_nodes": 31, "max_iter": 100} | 0.1666 | 71.4 |
| {"learning_rate": 0.1, "max_leaf_nodes": 15, "max_iter": 100} | 0.1661 | 48.6 |
