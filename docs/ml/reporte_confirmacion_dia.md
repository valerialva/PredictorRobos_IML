# Experimentos SC-012

- **A**: D18 (referencia)
- **B**: D18 + ampliadas (calendario y vecindad, D26)
- **C**: D18 + memoria larga
- **D**: C + puntaje del baseline
- **E**: C + ampliadas (calendario y vecindad)

## Dia

Corte de datos 2026-08-31; hash del dataset `6a6e28af6d82`; semilla 42. Solo validación (2025); la prueba 2026 no se toca. 9 combinaciones probadas (todas aparecen).

| Experimento | Modelo | Parámetros | Recencia (años) | Variables | Prom. Recall@K | Baseline | Prom. baseline | Meses ganados | Cumple D21 | s |
|---|---|---|---|---|---|---|---|---|---|---|
| C | HGB_CLF | `{'learning_rate': 0.05, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 21 | 0.2834 | MEDIA_MOVIL | 0.2463 | 12/12 | sí | 27.8 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': 'balanced'}` | — | 21 | 0.2829 | MEDIA_MOVIL | 0.2463 | 12/12 | sí | 9.1 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': 'balanced'}` | — | 21 | 0.2823 | MEDIA_MOVIL | 0.2463 | 12/12 | sí | 27.8 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | — | 21 | 0.2814 | MEDIA_MOVIL | 0.2463 | 12/12 | sí | 29.1 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | — | 21 | 0.2811 | MEDIA_MOVIL | 0.2463 | 12/12 | sí | 40.9 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100, 'class_weight': None}` | — | 21 | 0.2800 | MEDIA_MOVIL | 0.2463 | 12/12 | sí | 12.0 |
| C | HGB_CLF | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300, 'class_weight': None}` | — | 21 | 0.2797 | MEDIA_MOVIL | 0.2463 | 12/12 | sí | 22.0 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | — | 21 | 0.2786 | MEDIA_MOVIL | 0.2463 | 12/12 | sí | 38.6 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | — | 21 | 0.2764 | MEDIA_MOVIL | 0.2463 | 12/12 | sí | 61.9 |
