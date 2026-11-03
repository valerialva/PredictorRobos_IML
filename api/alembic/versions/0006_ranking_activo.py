"""vista v_ranking_activo y una versión activa por horizonte

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-03 10:00:00
"""
from alembic import op

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Una versión activa por granularidad (antes, una en toda la tabla); una activa debe tener granularidad.
    op.execute("DROP INDEX ux_version_modelo_activa")
    op.execute("CREATE UNIQUE INDEX ux_version_modelo_activa ON version_modelo (granularidad) WHERE es_activa")
    op.execute("ALTER TABLE version_modelo ADD CONSTRAINT ck_version_modelo_activa_granularidad CHECK (NOT es_activa OR granularidad IS NOT NULL)")
    # Predicciones de los modelos activos, en su propio horizonte. Sin hiperparámetros ni el puntaje bruto.
    op.execute("""
        CREATE VIEW v_ranking_activo AS
        SELECT  p.id_colonia, c.nombre_oficial AS colonia, c.latitud, c.longitud,
                p.fecha_objetivo, p.horizonte, p.score_riesgo, p.nivel_prioridad, p.posicion_ranking, p.en_top_k,
                p.variables_influyentes,
                m.nombre_algoritmo AS modelo, m.version AS version_modelo, m.version_dataset
        FROM    prediccion_riesgo p
        JOIN    version_modelo    m ON m.id_version_modelo = p.id_version_modelo AND m.es_activa AND m.granularidad = p.horizonte
        JOIN    colonia           c ON c.id_colonia        = p.id_colonia
    """)
    op.execute("GRANT SELECT ON v_ranking_activo TO claude_lector")


def downgrade() -> None:
    op.execute("DROP VIEW v_ranking_activo")
    op.execute("ALTER TABLE version_modelo DROP CONSTRAINT ck_version_modelo_activa_granularidad")
    op.execute("DROP INDEX ux_version_modelo_activa")
    op.execute("CREATE UNIQUE INDEX ux_version_modelo_activa ON version_modelo (es_activa) WHERE es_activa")
