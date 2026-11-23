# Experimentos SC-012

- **A**: D18 (referencia)
- **B**: D18 + ampliadas (calendario y vecindad, D26)
- **C**: D18 + memoria larga
- **D**: C + puntaje del baseline
- **E**: C + ampliadas (calendario y vecindad)

## Semana

Corte de datos 2026-08-31; hash del dataset `79f3db081775`; semilla 42. Solo validación (2025); la prueba 2026 no se toca. 9 combinaciones probadas (todas aparecen).

| Experimento | Modelo | Parámetros | Recencia (años) | Variables | Prom. Recall@K | Baseline | Prom. baseline | Meses ganados | Cumple D21 | s |
|---|---|---|---|---|---|---|---|---|---|---|
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': 'balanced'}` | — | 24 | 0.1909 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 611.7 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | — | 24 | 0.1894 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 217.4 |
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': 'balanced'}` | — | 24 | 0.1888 | MEDIA_MOVIL_8 | 0.1884 | 5/12 | no | 238.7 |
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': None}` | — | 24 | 0.1887 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 208.4 |
| E | HGB_CLF | `{'learning_rate': 0.05, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 24 | 0.1875 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 617.7 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | — | 24 | 0.1858 | MEDIA_MOVIL_8 | 0.1884 | 5/12 | no | 424.0 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | — | 24 | 0.1847 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 1559.6 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | — | 24 | 0.1845 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 648.8 |
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 24 | 0.1835 | MEDIA_MOVIL_8 | 0.1884 | 5/12 | no | 602.0 |
