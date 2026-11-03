"""SC-008 L8: `pasos` (horizonte en periodos) en prediccion_riesgo y v_ranking_activo por grupo de horizonte

- prediccion_riesgo.pasos: periodos entre el último dato y el periodo predicho (1 = lo de siempre). La unicidad incluye `pasos`.
- v_ranking_activo: solo las predicciones cuyo `pasos` cae en el grupo (horizonte_min a horizonte_max) de una versión activa; las versiones sin
  grupo son de un paso. Agrega la columna `pasos`.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-04 00:00:00
"""
from alembic import op

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None

VISTA_ANTERIOR = """
    CREATE VIEW v_ranking_activo AS
    SELECT  p.id_colonia, c.nombre_oficial AS colonia, c.latitud, c.longitud,
            p.fecha_objetivo, p.horizonte, p.score_riesgo, p.nivel_prioridad, p.posicion_ranking, p.en_top_k,
            p.variables_influyentes,
            m.nombre_algoritmo AS modelo, m.version AS version_modelo, m.version_dataset
    FROM    prediccion_riesgo p
    JOIN    version_modelo    m ON m.id_version_modelo = p.id_version_modelo AND m.es_activa AND m.granularidad = p.horizonte
    JOIN    colonia           c ON c.id_colonia        = p.id_colonia
"""
VISTA_NUEVA = """
    CREATE VIEW v_ranking_activo AS
    SELECT  p.id_colonia, c.nombre_oficial AS colonia, c.latitud, c.longitud,
            p.fecha_objetivo, p.horizonte, p.score_riesgo, p.nivel_prioridad, p.posicion_ranking, p.en_top_k,
            p.variables_influyentes,
            m.nombre_algoritmo AS modelo, m.version AS version_modelo, m.version_dataset, p.pasos
    FROM    prediccion_riesgo p
    JOIN    version_modelo    m ON m.id_version_modelo = p.id_version_modelo AND m.es_activa AND m.granularidad = p.horizonte
                               AND p.pasos BETWEEN coalesce(m.horizonte_min, 1) AND coalesce(m.horizonte_max, 1)
    JOIN    colonia           c ON c.id_colonia        = p.id_colonia
"""


def upgrade() -> None:
    op.execute("DROP VIEW v_ranking_activo")
    op.execute("ALTER TABLE prediccion_riesgo ADD COLUMN pasos smallint NOT NULL DEFAULT 1, ADD CONSTRAINT ck_prediccion_pasos CHECK (pasos >= 1)")
    op.execute("ALTER TABLE prediccion_riesgo DROP CONSTRAINT uq_prediccion_version_colonia_fecha_horizonte")
    op.execute("ALTER TABLE prediccion_riesgo ADD CONSTRAINT uq_prediccion_version_colonia_fecha_horizonte "
               "UNIQUE (id_version_modelo, id_colonia, fecha_objetivo, horizonte, pasos)")
    op.execute(VISTA_NUEVA)
    op.execute("GRANT SELECT ON v_ranking_activo TO claude_lector")


def downgrade() -> None:
    op.execute("DROP VIEW v_ranking_activo")
    op.execute("DELETE FROM prediccion_riesgo WHERE pasos > 1")  # el esquema anterior no distingue pasos
    op.execute("ALTER TABLE prediccion_riesgo DROP CONSTRAINT uq_prediccion_version_colonia_fecha_horizonte")
    op.execute("ALTER TABLE prediccion_riesgo ADD CONSTRAINT uq_prediccion_version_colonia_fecha_horizonte "
               "UNIQUE (id_version_modelo, id_colonia, fecha_objetivo, horizonte)")
    op.execute("ALTER TABLE prediccion_riesgo DROP CONSTRAINT ck_prediccion_pasos, DROP COLUMN pasos")
    op.execute(VISTA_ANTERIOR)
    op.execute("GRANT SELECT ON v_ranking_activo TO claude_lector")
