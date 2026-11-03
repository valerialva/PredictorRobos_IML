# SC-008 · Evidencia

Una sección por capa: comando, resultado **antes** (pruebas en rojo), resultado **después** (verde, contra el stack real) y commit. Plan: L1 CSV, L2 corte dinámico y universo, L3 modelos por grupo de horizonte, L4 calendario y vecindad, L5 evaluación por horizonte, L6 registro de corridas, L7 gobierno de activar, L8 API con `pasos`.

Inicio: 2026-11-03 · Rama `feat/sc-008-multihorizonte` (desde `feat/sc-007-saneamiento`). Cambio respecto al plan: la migración es la `0008` (la `0007` ya existe).

## L2 · Corte dinámico (D23) y universo de colonias (R18, D24)

**Comando:** `docker compose run --rm pipeline python -m pytest tests/test_corte_universo.py -q` (pruebas nuevas, escritas antes).

| | Resultado |
|---|---|
| Antes (rojo) | `12 failed`: `config.protocolo` y `ev.colonias_conocidas` no existían; con el corte `2026-09-30` septiembre salía `descartado`; la validación veía las colonias 98 y 99 (primer robo en 2025 y 2026). |
| Después (verde) | `12 passed`; suite completa del pipeline `224 passed` (212 de antes + 12), contra `riesgo_robos_test`. |

**Cambios:** `config.PRUEBA` pasa a `PRUEBA_INICIO` y `config.protocolo(corte)` (solo se mueve el final de la prueba; entrenamiento, validación y D21 intactos); `evaluar.particion(..., corte)`; `evaluar.colonias_conocidas` y `en_universo`: la validación usa las colonias con robos hasta 2024-12-31 y la prueba y las predicciones, hasta 2025-12-31 (en `evaluar`, `evaluar_prueba`, `modelos.correr` y `predecir.ejecutar`). `version_modelo.periodo_eval_fin` guarda el corte real.

**Sin cambio de hash:** el panel no cambia (el universo se aplica al evaluar), así que `hash_panel` y `HASH_ALGORITMO` siguen igual; las versiones 34 y 35 quedan como están.

**Límite:** el universo se calcula sobre las filas con historia (desde 2020-01-29 en día), no sobre el panel completo.
