# Experimentos SC-011

- **A**: D18 (referencia)
- **B**: D18 + ampliadas (calendario y vecindad, D26)
- **C**: D18 + memoria larga
- **D**: C + puntaje del baseline
- **E**: C + ampliadas (calendario y vecindad)

## Dia

Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82`; semilla 42. Solo validación (2025); la prueba 2026 no se toca. 18 combinaciones probadas (todas aparecen).

| Experimento | Modelo | Parámetros | Recencia (años) | Variables | Prom. Recall@K | Baseline | Prom. baseline | Meses ganados | Cumple D21 | s |
|---|---|---|---|---|---|---|---|---|---|---|
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | — | 21 | 0.1788 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 420.8 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | — | 29 | 0.1787 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 32.9 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | — | 21 | 0.1785 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 239.4 |
| C | HGB_CLF | `{'learning_rate': 0.05, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 21 | 0.1785 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 409.8 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': 'balanced'}` | — | 21 | 0.1779 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 293.1 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | — | 29 | 0.1774 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 46.5 |
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': 'balanced'}` | — | 29 | 0.1774 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 15.0 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': 'balanced'}` | — | 21 | 0.1773 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 886.0 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | — | 21 | 0.1770 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 674.0 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': None}` | — | 21 | 0.1769 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 218.7 |
| E | HGB_CLF | `{'learning_rate': 0.05, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 29 | 0.1769 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 30.6 |
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': None}` | — | 29 | 0.1764 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 12.8 |
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': 'balanced'}` | — | 29 | 0.1751 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 31.2 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | — | 29 | 0.1750 | MEDIA_MOVIL | 0.1596 | 9/12 | sí | 38.3 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | — | 21 | 0.1747 | MEDIA_MOVIL | 0.1596 | 9/12 | sí | 1292.6 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | — | 29 | 0.1746 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 73.7 |
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 29 | 0.1742 | MEDIA_MOVIL | 0.1596 | 9/12 | sí | 33.2 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 21 | 0.1740 | MEDIA_MOVIL | 0.1596 | 10/12 | sí | 720.9 |
