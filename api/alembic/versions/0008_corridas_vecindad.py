"""SC-008 L6: registro de corridas del pipeline, coordenadas para la vecindad y grupo de horizonte en version_modelo

- corrida_pipeline: una fila por corrida (OK o ERROR); pipeline_ml solo inserta y lee, así que el registro no se reescribe.
- v_colonia_vecindad: id y coordenadas de las colonias activas con punto; pipeline_ml no lee la tabla colonia (solo esta vista).
- version_modelo: horizonte_min y horizonte_max (grupo de pasos) y version_dataset de 64 caracteres (el hash completo).
  v_ranking_activo depende de version_dataset: se recrea igual.

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-03 22:00:00
"""
from alembic import op

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None

ROL = "pipeline_ml"
MODULOS = ("PANEL", "DIAGNOSTICO", "REPORTE", "EVALUAR", "MODELOS", "PREDECIR")

VISTA_RANKING = """
    CREATE VIEW v_ranking_activo AS
    SELECT  p.id_colonia, c.nombre_oficial AS colonia, c.latitud, c.longitud,
            p.fecha_objetivo, p.horizonte, p.score_riesgo, p.nivel_prioridad, p.posicion_ranking, p.en_top_k,
            p.variables_influyentes,
            m.nombre_algoritmo AS modelo, m.version AS version_modelo, m.version_dataset
    FROM    prediccion_riesgo p
    JOIN    version_modelo    m ON m.id_version_modelo = p.id_version_modelo AND m.es_activa AND m.granularidad = p.horizonte
    JOIN    colonia           c ON c.id_colonia        = p.id_colonia
"""


def upgrade() -> None:
    modulos = ", ".join(f"'{m}'" for m in MODULOS)
    op.execute(f"""
        CREATE TABLE corrida_pipeline (
            id_corrida      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            modulo          VARCHAR(12) NOT NULL CHECK (modulo IN ({modulos})),
            granularidad    VARCHAR(6)  CHECK (granularidad IN ('DIA', 'SEMANA')),
            grupo_horizonte VARCHAR(10),
            hash_dataset    VARCHAR(64),
            hash_algoritmo  SMALLINT,
            semilla         INTEGER,
            corte           DATE,
            parametros      JSONB,
            resultado       JSONB,
            estado          VARCHAR(5)  NOT NULL CHECK (estado IN ('OK', 'ERROR')),
            error           TEXT,
            iniciada_en     TIMESTAMPTZ NOT NULL DEFAULT now(),
            terminada_en    TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_corrida_pipeline_modulo ON corrida_pipeline (modulo, terminada_en DESC)")
    op.execute(f"GRANT SELECT, INSERT ON corrida_pipeline TO {ROL}")  # sin UPDATE, DELETE ni TRUNCATE
    op.execute("GRANT SELECT ON corrida_pipeline TO claude_lector")

    op.execute("""
        CREATE VIEW v_colonia_vecindad AS
        SELECT id_colonia, latitud, longitud FROM colonia
        WHERE activa AND latitud IS NOT NULL AND longitud IS NOT NULL
    """)
    op.execute(f"GRANT SELECT ON v_colonia_vecindad TO {ROL}")

    op.execute("DROP VIEW v_ranking_activo")
    op.execute("ALTER TABLE version_modelo ALTER COLUMN version_dataset TYPE varchar(64)")
    op.execute(VISTA_RANKING)
    op.execute("GRANT SELECT ON v_ranking_activo TO claude_lector")
    op.execute("""
        ALTER TABLE version_modelo
            ADD COLUMN horizonte_min smallint,
            ADD COLUMN horizonte_max smallint,
            ADD CONSTRAINT ck_version_modelo_horizonte CHECK (
                (horizonte_min IS NULL AND horizonte_max IS NULL) OR (horizonte_min >= 1 AND horizonte_max >= horizonte_min))
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE version_modelo DROP CONSTRAINT ck_version_modelo_horizonte, DROP COLUMN horizonte_max, DROP COLUMN horizonte_min")
    op.execute("DROP VIEW v_ranking_activo")
    op.execute("UPDATE version_modelo SET version_dataset = left(version_dataset, 30)")  # el tipo anterior no admite más
    op.execute("ALTER TABLE version_modelo ALTER COLUMN version_dataset TYPE varchar(30)")
    op.execute(VISTA_RANKING)
    op.execute("GRANT SELECT ON v_ranking_activo TO claude_lector")
    op.execute("DROP VIEW v_colonia_vecindad")
    op.execute("DROP TABLE corrida_pipeline")
