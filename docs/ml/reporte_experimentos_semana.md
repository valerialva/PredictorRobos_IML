# Experimentos SC-012

- **A**: D18 (referencia)
- **B**: D18 + ampliadas (calendario y vecindad, D26)
- **C**: D18 + memoria larga
- **D**: C + puntaje del baseline

## Semana

Corte de datos 2026-08-31; hash del dataset `79f3db081775`; semilla 42. Solo validación (2025); la prueba 2026 no se toca. 36 combinaciones probadas (todas aparecen).

| Experimento | Modelo | Parámetros | Recencia (años) | Variables | Prom. Recall@K | Baseline | Prom. baseline | Meses ganados | Cumple D21 | s |
|---|---|---|---|---|---|---|---|---|---|---|
| D | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': None}` | — | 19 | 0.1901 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 5.4 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': None}` | — | 18 | 0.1901 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 5.1 |
| D | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | — | 19 | 0.1886 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 4.6 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | — | 18 | 0.1886 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 6.7 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': 'balanced'}` | — | 18 | 0.1885 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 11.0 |
| D | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': 'balanced'}` | — | 19 | 0.1885 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 14.2 |
| D | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 19 | 0.1885 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 20.7 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 18 | 0.1885 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 10.6 |
| C | HGB_CLF | `{'learning_rate': 0.05, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 18 | 0.1880 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 16.0 |
| D | HGB_CLF | `{'learning_rate': 0.05, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 19 | 0.1880 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 18.8 |
| D | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': 'balanced'}` | — | 19 | 0.1878 | MEDIA_MOVIL_8 | 0.1884 | 5/12 | no | 8.3 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': 'balanced'}` | — | 18 | 0.1878 | MEDIA_MOVIL_8 | 0.1884 | 5/12 | no | 8.7 |
| D | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | — | 19 | 0.1872 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 7.8 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | — | 18 | 0.1872 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 8.4 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | — | 18 | 0.1862 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 16.0 |
| D | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | — | 19 | 0.1862 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 18.0 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | — | 18 | 0.1836 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 18.9 |
| D | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | — | 19 | 0.1836 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 24.5 |
| B | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': 'balanced'}` | — | 13 | 0.1748 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 9.1 |
| B | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | — | 13 | 0.1742 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 4.5 |
| B | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': None}` | — | 13 | 0.1741 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 4.8 |
| B | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | — | 13 | 0.1737 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 11.0 |
| B | HGB_CLF | `{'learning_rate': 0.05, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 13 | 0.1726 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 15.4 |
| B | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 13 | 0.1722 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 12.8 |
| B | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': 'balanced'}` | — | 13 | 0.1716 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 11.4 |
| B | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | — | 13 | 0.1709 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 9.1 |
| A | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | — | 7 | 0.1704 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 5.6 |
| B | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | — | 13 | 0.1694 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 15.3 |
| A | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': 'balanced'}` | — | 7 | 0.1689 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 4.3 |
| A | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': None}` | — | 7 | 0.1670 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 3.0 |
| A | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | — | 7 | 0.1668 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 9.5 |
| A | HGB_CLF | `{'learning_rate': 0.05, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 7 | 0.1662 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 7.4 |
| A | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': 'balanced'}` | — | 7 | 0.1662 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 7.4 |
| A | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | — | 7 | 0.1642 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 25.9 |
| A | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 7 | 0.1626 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 8.2 |
| A | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | — | 7 | 0.1624 | MEDIA_MOVIL_8 | 0.1884 | 1/12 | no | 14.6 |
