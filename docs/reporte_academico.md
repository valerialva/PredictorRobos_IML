# Reporte académico final — Riesgo Robos en León

**Autora:** Diana Valeria Estrada Alvarez, Ing. en Inteligencia Artificial, 7.º semestre, Universidad Iberoamericana León.
**Materia:** Integración de Aplicaciones de ML · **Profesor:** Ricardo Daniel Medrano Cadena.
**Versión:** 1.0 (candidata), 3 de noviembre de 2026. Plan de referencia: `docs/planProyecto.docx` v1.2.

> Borrador para revisión de la autora. Las cifras salen de `docs/ml/reporte_final.md` y de las corridas de pruebas del 2026-11-03; no se agregó ninguna que no esté en esos documentos.

## 1. Problema y objetivo
La Secretaría de Seguridad de León necesita priorizar dónde concentrar la prevención de robos. La plataforma estima un **índice de riesgo 0–100** por colonia y periodo (día o semana) a partir de robos *reportados* a la Fiscalía, y lo muestra en un ranking, un mapa de puntos y un detalle por colonia. El índice es **prioridad relativa, no probabilidad**; es apoyo a la decisión con revisión humana. Incluye un módulo de gestión de «accidentes» (robos reportados) con borrado lógico, historial y roles.

## 2. Datos
- Fuente: CSV de la Fiscalía 2020–2026 (≈56 mil registros, enero de 2020 a agosto de 2026). Se descartó `calle`; no se guarda ningún dato personal.
- Colonias normalizadas con alias; 16,747 de 56,623 registros (29.6 %) no tienen colonia utilizable y quedan fuera del modelo.
- Calidad y diagnóstico: `docs/ml/diagnostico_dispersion.md`, `docs/saneamiento_evidencia.md`. Alta de datos adicionales por encuesta o CSV, siempre vía `v_accidentes_activos` (excluye eliminados).

## 3. Metodología (pipeline por lotes, `pipeline/`)
1. **Panel colonia-periodo** sin duplicados y con periodos en cero; calendario y rezagos sin fuga de información (predecir D con datos hasta D-1; semana ISO con datos hasta el domingo anterior).
2. **Etiqueta:** en día, «la colonia tuvo al menos 1 robo» (D17); en semana, 20 % superior entre colonias con robo.
3. **Validación con corte temporal** (`docs/ml/protocolo_validacion.md`): entrenamiento 2020–2024, validación 2025, prueba 2026 (hasta el corte de datos), medida **una sola vez**.
4. **Baselines:** aleatorio y media móvil (28 días / 4 u 8 semanas). **Candidatos:** modelos lineales/Poisson, bosques y gradient boosting con rejilla corta.
5. **Métricas:** Recall@K, Precision@K (K = 10, 20, 50), F1 con umbral elegido en validación y PR-AUC.
6. **Regla D21:** un candidato reemplaza al baseline solo si mejora el promedio de Recall@K en validación **y** gana en al menos 8 de 12 meses.
7. **Reproducibilidad:** semilla fija y hash del dataset en cada corrida (`corrida_pipeline`); predicciones versionadas en `prediccion_riesgo`. Activar un modelo es una acción de `ADMIN_DATOS` con motivo y bitácora (SC-004, SC-008).
8. **Multihorizonte (SC-008):** modelos por grupo de horizonte (día: 1, 2–7, 8–14, 15–28, 29–70; semana: 1, 2–3, 4–6, 7–10).

## 4. Resultados (prueba 2026-01-01 a 2026-08-31)
Ningún candidato cumplió D21, así que **el modelo oficial es el baseline** (media móvil) en ambas granularidades.

| Granularidad | Modelo | Recall@10 | Recall@20 | Recall@50 | PR-AUC |
|---|---|---|---|---|---|
| Día | Aleatorio | 0.009 | 0.022 | 0.052 | 0.018 |
| Día | Media móvil | 0.075 | 0.115 | 0.209 | 0.048 |
| Semana | Aleatorio | 0.017 | 0.025 | 0.055 | 0.094 |
| Semana | Media móvil (8) | 0.082 | 0.128 | 0.226 | 0.235 |

Promedio de Recall@K validación → prueba: día 0.159 → 0.133 (aleatorio 0.028); semana 0.188 → 0.145 (aleatorio 0.032). El baseline supera con claridad al azar y mantiene su ventaja mes a mes y trimestre a trimestre (detalle en `docs/ml/reporte_final.md`), pero el desempeño absoluto es modesto y cae de validación a prueba: el índice sirve para **ordenar prioridades**, no para anticipar eventos.

## 5. Arquitectura y calidad de software
Front estático (nginx) → API FastAPI (JWT, roles MANDO/ANALISTA/ADMIN_DATOS) → PostgreSQL 16; ML por lotes con rol propio `pipeline_ml` (`SELECT` en vistas, `INSERT` en tablas de modelo). Diagramas: `docs/Riesgo_Robos_Leon_Diagramas.drawio`. Todo corre en Docker Compose.
Pruebas (2026-11-03): `pytest` del pipeline 337, `pytest` de la API 14, humo de riesgo 385 comprobaciones, humo del front 55, `prueba_api.sh` (roles y CRUD); todas encadenadas en `scripts/ci.sh` y en GitHub Actions. Evidencia visual: `docs/pruebas.md`, `docs/sc009_evidencia.md`.

## 6. Limitaciones
- **Subregistro** de denuncias; la tasa varía entre colonias y en el tiempo.
- **Sin hora** ni coordenadas del evento; mapa de puntos por colonia, sin cartografía validada (no hay mapa coroplético).
- Cerca de 30 % de registros sin colonia quedan fuera.
- Riesgo de **retroalimentación** (más patrullaje, más reportes).
- Datos hasta 2026-08-31; el reentrenamiento por grupo con datos de septiembre en la base real queda pendiente (SC-008).
- Sin pantallas para activar modelo, elegir horizonte ni importar CSV (existen en la API).
- Token de sesión en `sessionStorage`; las teselas de OpenStreetMap revelan la zona consultada.
- El plan v1.1 mencionaba React + TypeScript; se implementó front estático y el plan v1.2 lo refleja.

## 7. Ética, privacidad y gobernanza
Resultados agregados por colonia, nunca por domicilio, persona o evento; sin calle ni datos personales en BD, API ni interfaz. Borrado lógico con motivo y historial de cada alta, cambio, baja y restauración con usuario y valores anteriores y nuevos. Permisos por rol aplicados en la API. Cada pantalla de riesgo indica el modelo activo, su fecha de entrenamiento y los datos que usa, distingue estimado de histórico y avisa si los datos cambiaron tras entrenar. Los cambios de datos **no reentrenan** solos. Guía para quien consulta: `docs/guia_interpretacion.md`.

## 8. Trazabilidad de actividades
| # | Actividad del plan | Dónde queda |
|---|---|---|
| 1–3 | Extracción, limpieza, diagnóstico | ETL `api/app/etl/`, `docs/saneamiento_evidencia.md`, `docs/ml/diagnostico_dispersion.md` |
| 4–5 | Panel colonia-fecha, calendario y rezagos | `pipeline/pipeline/` (panel, variables), `docs/ml/variables.md` |
| 6–8 | Baseline, modelos, evaluación temporal, predicciones | `docs/ml/` (plan_modelos, reporte_baseline, reporte_modelos, reporte_final) |
| 9–10 | Diseño técnico, API inicial, mapa y capa de riesgo | A3/A4/A5, SC-005, SC-009 |
| 11–12 | API y página de gestión de accidentes | `api/app/routers/accidentes.py`, `importar.py`, `web/accidentes.html` |
| 13 | Ranking, filtros y dashboard explicativo | `web/index.html`, SC-009 |
| 14 | Pruebas, documentación, despliegue y cierre | SC-010: `scripts/ci.sh`, `.github/workflows/ci.yml`, este reporte |

Solicitudes de cambio SC-001 a SC-010: `docs/solicitudes_cambio.md`. Riesgos y pendientes: `docs/pendientes.md`.
