-- Datos sintéticos para scripts/prueba_riesgo.sh. Se cargan en la base riesgo_robos_test, nunca en la real.
-- Siete colonias (la F sin coordenadas, la G sin predicciones), dos versiones de modelo sin activar y robos de ejemplo.
INSERT INTO colonia (nombre_oficial, nombre_normalizado, latitud, longitud) VALUES
  ('Colonia Prueba A', 'colonia prueba a', 21.1301, -101.6801),
  ('Colonia Prueba B', 'colonia prueba b', 21.1302, -101.6802),
  ('Colonia Prueba C', 'colonia prueba c', 21.1303, -101.6803),
  ('Colonia Prueba D', 'colonia prueba d', 21.1304, -101.6804),
  ('Colonia Prueba E', 'colonia prueba e', 21.1305, -101.6805),
  ('Colonia Prueba F', 'colonia prueba f', NULL, NULL),
  ('Colonia Prueba G', 'colonia prueba g', 21.1307, -101.6807);

-- Versiones DIA y SEMANA (baseline de ejemplo), ambas inactivas. entrenado_en = ahora: los cambios de datos posteriores lo marcan.
INSERT INTO version_modelo (nombre_algoritmo, version, version_dataset, variables_usadas, hiperparametros, periodo_eval_inicio, periodo_eval_fin,
                            k_evaluacion, recall_at_k, precision_at_k, f1_score, pr_auc, supera_baseline, fecha_corte_datos, metricas_validacion,
                            metricas_prueba, granularidad)
SELECT 'BASELINE_PROMEDIO', v.version, 'hashdeprueba', '["rezago_1"]', '{"parametros": {}}', '2026-01-01', '2026-01-31',
       20, 0.1150, 0.1007, 0.1097, 0.0485, NULL, '2026-01-31',
       '{"modelo": "MEDIA_MOVIL", "resultados": {"MEDIA_MOVIL": {"resumen": {"recall_at_20": 0.14}}}}',
       '{"modelo": "MEDIA_MOVIL", "resultados": {"MEDIA_MOVIL": {"resumen": {"recall_at_20": 0.115}}}}', v.granularidad
FROM (VALUES ('dia-prueba', 'DIA'), ('semana-prueba', 'SEMANA')) AS v(version, granularidad);

-- Predicciones DIA del 2026-02-01 al 2026-02-05. A sube de 90 a 100 el último día; el orden es A, B, C, D, E, F.
INSERT INTO prediccion_riesgo (id_version_modelo, id_colonia, fecha_objetivo, horizonte, score_riesgo, puntaje, nivel_prioridad, posicion_ranking, en_top_k)
SELECT (SELECT id_version_modelo FROM version_modelo WHERE version = 'dia-prueba'), c.id_colonia, d::date, 'DIA',
       CASE WHEN c.nombre_oficial = 'Colonia Prueba A' AND d::date = '2026-02-05' THEN 100 ELSE x.indice END,
       x.puntaje,
       CASE WHEN x.indice > 70 THEN 'MUY_ALTO' WHEN x.indice >= 56 THEN 'ALTO' WHEN x.indice >= 30 THEN 'MODERADO' ELSE 'BAJO' END,
       x.posicion, x.posicion <= 2
FROM generate_series('2026-02-01'::date, '2026-02-05'::date, '1 day') AS d
JOIN (VALUES ('Colonia Prueba A', 90, 3.0, 1), ('Colonia Prueba B', 72, 2.0, 2), ('Colonia Prueba C', 60, 1.0, 3),
             ('Colonia Prueba D', 40, 0.5, 4), ('Colonia Prueba E', 10, 0.1, 5), ('Colonia Prueba F', 0, 0.0, 6)) AS x(nombre, indice, puntaje, posicion) ON true
JOIN colonia c ON c.nombre_oficial = x.nombre;

-- Predicciones SEMANA (lunes 2026-02-02 y 2026-02-09): A y B invertidos la segunda semana.
INSERT INTO prediccion_riesgo (id_version_modelo, id_colonia, fecha_objetivo, horizonte, score_riesgo, puntaje, nivel_prioridad, posicion_ranking, en_top_k)
SELECT (SELECT id_version_modelo FROM version_modelo WHERE version = 'semana-prueba'), c.id_colonia, s.lunes, 'SEMANA', x.indice, x.puntaje,
       CASE WHEN x.indice > 70 THEN 'MUY_ALTO' WHEN x.indice >= 56 THEN 'ALTO' WHEN x.indice >= 30 THEN 'MODERADO' ELSE 'BAJO' END, x.posicion, x.posicion <= 2
FROM (VALUES ('2026-02-02'::date, 'Colonia Prueba A', 100, 5.0, 1), ('2026-02-02', 'Colonia Prueba B', 50, 2.0, 2),
             ('2026-02-09', 'Colonia Prueba B', 100, 6.0, 1), ('2026-02-09', 'Colonia Prueba A', 50, 3.0, 2)) AS x(lunes, nombre, indice, puntaje, posicion)
JOIN colonia c ON c.nombre_oficial = x.nombre
JOIN (SELECT DISTINCT '2026-02-02'::date AS lunes UNION SELECT '2026-02-09') s ON s.lunes = x.lunes;

-- Robos de ejemplo (origen ENCUESTA): A tiene 2 vigentes en enero, 1 eliminado en enero y 1 vigente en febrero; B 1 en febrero.
INSERT INTO robo_reportado (id_tipo_robo, id_colonia, fecha_hecho, forma_accion, estado_colonia, origen, eliminado)
SELECT t.id_tipo_robo, c.id_colonia, r.fecha::date, 'SIN_VIOLENCIA', 'VALIDADA', 'ENCUESTA', r.eliminado
FROM (VALUES ('Colonia Prueba A', '2026-01-10', 'CASA_HABITACION', false), ('Colonia Prueba A', '2026-01-20', 'NEGOCIO', false),
             ('Colonia Prueba A', '2026-01-15', 'CASA_HABITACION', true), ('Colonia Prueba A', '2026-02-03', 'CASA_HABITACION', false),
             ('Colonia Prueba B', '2026-02-04', 'NEGOCIO', false)) AS r(colonia, fecha, tipo, eliminado)
JOIN colonia c ON c.nombre_oficial = r.colonia
JOIN tipo_robo t ON t.clave = r.tipo;

-- Relleno para pytest del pipeline (R15): 40 colonias con un robo vigente cada una, para que v_accidentes_activos traiga más colonias que K (20 o 50).
-- Van sin predicciones y fuera de todo rango que consulte este script (2020-01-02), así que no cambian los resultados de las pruebas de riesgo.
INSERT INTO colonia (nombre_oficial, nombre_normalizado, latitud, longitud)
SELECT format('Colonia Relleno %s', lpad(n::text, 2, '0')), format('colonia relleno %s', lpad(n::text, 2, '0')), 21.20 + n * 0.001, -101.70 - n * 0.001
FROM generate_series(1, 40) AS n;
INSERT INTO robo_reportado (id_tipo_robo, id_colonia, fecha_hecho, forma_accion, estado_colonia, origen)
SELECT (SELECT id_tipo_robo FROM tipo_robo ORDER BY id_tipo_robo LIMIT 1), c.id_colonia, '2020-01-02', 'SIN_VIOLENCIA', 'VALIDADA', 'ENCUESTA'
FROM colonia c WHERE c.nombre_oficial LIKE 'Colonia Relleno %';
