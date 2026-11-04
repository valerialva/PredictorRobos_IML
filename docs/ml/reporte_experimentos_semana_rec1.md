# Experimentos SC-011

- **A**: D18 (referencia)
- **B**: D18 + ampliadas (calendario y vecindad, D26)
- **C**: D18 + memoria larga
- **D**: C + puntaje del baseline
- **E**: C + ampliadas (calendario y vecindad)

## Semana

Corte de datos 2026-08-31; hash del dataset `79f3db081775`; semilla 42. Solo validación (2025); la prueba 2026 no se toca. 8 combinaciones probadas (todas aparecen).

| Experimento | Modelo | Parámetros | Recencia (años) | Variables | Prom. Recall@K | Baseline | Prom. baseline | Meses ganados | Cumple D21 | s |
|---|---|---|---|---|---|---|---|---|---|---|
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | 1.0 | 18 | 0.1913 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 17.3 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | 1.0 | 18 | 0.1910 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 5.1 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 100}` | 1.0 | 24 | 0.1909 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 3.7 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | 1.0 | 24 | 0.1898 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 13.4 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 100}` | 1.0 | 24 | 0.1884 | MEDIA_MOVIL_8 | 0.1884 | 7/12 | no | 5.8 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 15, 'max_iter': 300}` | 1.0 | 18 | 0.1872 | MEDIA_MOVIL_8 | 0.1884 | 5/12 | no | 26.1 |
| C | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | 1.0 | 18 | 0.1860 | MEDIA_MOVIL_8 | 0.1884 | 6/12 | no | 36.3 |
| E | HGB_POISSON | `{'learning_rate': 0.1, 'max_leaf_nodes': 31, 'max_iter': 300}` | 1.0 | 24 | 0.1855 | MEDIA_MOVIL_8 | 0.1884 | 4/12 | no | 13.7 |
