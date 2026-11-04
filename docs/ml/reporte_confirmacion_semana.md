# Experimentos SC-011

- **A**: D18 (referencia)
- **B**: D18 + ampliadas (calendario y vecindad, D26)
- **C**: D18 + memoria larga
- **D**: C + puntaje del baseline
- **E**: C + ampliadas (calendario y vecindad)

## Semana

Corte de datos 2026-08-31; hash del dataset `79f3db081775`; semilla 42. Solo validación (2025); la prueba 2026 no se toca. 18 combinaciones probadas (todas aparecen).

| Experimento | Modelo | Parámetros | Recencia (años) | Variables | Prom. Recall@K | Baseline | Prom. baseline | Meses ganados | Cumple D21 | s |
|---|---|---|---|---|---|---|---|---|---|---|
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': 'balanced'}` | — | 24 | 0.3721 | MEDIA_MOVIL_8 | 0.3571 | 10/12 | sí | 3.8 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': 'balanced'}` | — | 18 | 0.3714 | MEDIA_MOVIL_8 | 0.3571 | 8/12 | sí | 3.3 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | — | 18 | 0.3703 | MEDIA_MOVIL_8 | 0.3571 | 8/12 | sí | 2.6 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | — | 24 | 0.3701 | MEDIA_MOVIL_8 | 0.3571 | 8/12 | sí | 3.1 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | — | 18 | 0.3692 | MEDIA_MOVIL_8 | 0.3571 | 7/12 | no | 4.3 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | — | 18 | 0.3690 | MEDIA_MOVIL_8 | 0.3571 | 8/12 | sí | 8.0 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | — | 18 | 0.3678 | MEDIA_MOVIL_8 | 0.3571 | 8/12 | sí | 12.4 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | — | 24 | 0.3676 | MEDIA_MOVIL_8 | 0.3571 | 6/12 | no | 9.4 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': None}` | — | 18 | 0.3669 | MEDIA_MOVIL_8 | 0.3571 | 8/12 | sí | 2.9 |
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': None}` | — | 24 | 0.3651 | MEDIA_MOVIL_8 | 0.3571 | 7/12 | no | 3.6 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | — | 24 | 0.3651 | MEDIA_MOVIL_8 | 0.3571 | 7/12 | no | 14.3 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | — | 24 | 0.3640 | MEDIA_MOVIL_8 | 0.3571 | 9/12 | sí | 29.0 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': 'balanced'}` | — | 18 | 0.3629 | MEDIA_MOVIL_8 | 0.3571 | 5/12 | no | 7.9 |
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': 'balanced'}` | — | 24 | 0.3618 | MEDIA_MOVIL_8 | 0.3571 | 5/12 | no | 11.3 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 18 | 0.3612 | MEDIA_MOVIL_8 | 0.3571 | 5/12 | no | 10.2 |
| E | HGB_CLF | `{'learning_rate': 0.05, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 24 | 0.3611 | MEDIA_MOVIL_8 | 0.3571 | 6/12 | no | 9.3 |
| C | HGB_CLF | `{'learning_rate': 0.05, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 18 | 0.3606 | MEDIA_MOVIL_8 | 0.3571 | 7/12 | no | 10.3 |
| E | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 24 | 0.3559 | MEDIA_MOVIL_8 | 0.3571 | 6/12 | no | 9.2 |
