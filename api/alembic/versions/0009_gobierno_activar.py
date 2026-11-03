"""SC-008 L7 (cierra SC-004): gobierno de activar un modelo

- activacion_modelo: quién activó qué juego de versiones, cuándo y por qué (motivo obligatorio), con las versiones que dejó de activar.
- Una versión activa por (granularidad, grupo de horizonte): los modelos directos por grupo (D25) conviven activos en la misma granularidad.
- pipeline_ml ya no actualiza version_modelo.es_activa (D9): activar es de la API (ADMIN_DATOS). Deja de existir `python -m pipeline.activar`.

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-03 23:00:00
"""
from alembic import op

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None

ROL = "pipeline_ml"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE activacion_modelo (
            id_activacion       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            id_corrida          BIGINT  NOT NULL REFERENCES corrida_pipeline(id_corrida),
            id_usuario          INTEGER NOT NULL REFERENCES usuario(id_usuario),
            motivo              TEXT    NOT NULL CHECK (length(btrim(motivo)) >= 10),
            versiones_activadas JSONB   NOT NULL,
            versiones_previas   JSONB   NOT NULL,
            activada_en         TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_activacion_modelo_fecha ON activacion_modelo (activada_en DESC)")
    op.execute("GRANT SELECT ON activacion_modelo TO claude_lector")
    op.execute("DROP INDEX ux_version_modelo_activa")
    op.execute("CREATE UNIQUE INDEX ux_version_modelo_activa ON version_modelo (granularidad, (coalesce(horizonte_min, 1))) WHERE es_activa")
    op.execute(f"REVOKE UPDATE (es_activa) ON version_modelo FROM {ROL}")


def downgrade() -> None:
    op.execute(f"GRANT UPDATE (es_activa) ON version_modelo TO {ROL}")
    op.execute("DROP INDEX ux_version_modelo_activa")
    op.execute("CREATE UNIQUE INDEX ux_version_modelo_activa ON version_modelo (granularidad) WHERE es_activa")
    op.execute("DROP TABLE activacion_modelo")
