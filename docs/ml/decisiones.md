# Decisiones del modelo

Registro de decisiones de diseño del módulo de ML. Cada decisión lleva fecha y motivo; si cambia, se agrega una fila nueva en lugar de borrar la anterior.

| # | Decisión | Fecha | Motivo |
|---|---|---|---|
| D1 | **Ubicación del código:** el pipeline de ML vive en `pipeline/` (carpeta propia en la raíz del repo, fuera de `api/`). | 2026-11-02 | El ML corre por lotes y no en la API: entrena, valida y escribe predicciones versionadas en `prediccion_riesgo`; la API solo lee. Separarlo evita acoplar dependencias de ML a la API y permite ejecutarlo de forma independiente. |
| D2 | **Unidad de modelado:** colonia-día (una fila por colonia y fecha). | 2026-11-02 | `fecha_hecho` solo tiene día (sin hora) y el plan fija colonia-fecha como unidad. El día es la granularidad más fina disponible; periodos más largos se obtienen agregando. |
| D3 | **Horizonte:** predecir el día D usando únicamente datos hasta D-1. | 2026-11-02 | Evita fuga de información del futuro. La validación usa corte temporal, sin mezclar pasado y futuro. |
| D4 | **Etiqueta:** 1 si la colonia está en el 20 % superior de robos del día **y** tiene al menos 1 robo ese día; 0 en otro caso. | 2026-11-02 | Es una prioridad relativa (ranking), no una probabilidad absoluta. Exigir al menos 1 robo evita marcar como prioritarias colonias sin eventos en días de poca actividad, donde el percentil 80 sería 0. Coincide con `umbral_percentil` (80) de `version_modelo`. |
| D5 | **`SIN_COLONIA` y `AMBIGUA`:** se excluyen del modelo y se reporta cuántos registros quedan fuera en cada corrida. Se leen siempre por `v_accidentes_activos` (sin eliminados). | 2026-11-02 | Sin colonia confiable no hay unidad colonia-día. Reportar el recuento hace visible el sesgo: al 2026-11-02 hay 16,747 de 56,623 registros vigentes en `SIN_COLONIA` (29.58 %) y 0 en `AMBIGUA` (el ETL no usa ese estado). |
| D6 | **Regla de selección:** si ningún candidato supera de forma estable al baseline (promedio histórico / media móvil), se queda el baseline. | 2026-11-02 | Es la regla del plan. Un modelo complejo que no mejora de forma estable al baseline no aporta y es más difícil de explicar y mantener. «Estable» se evalúa sobre varios cortes temporales, no en uno solo. |
