"""SC-001: robo_reportado.requiere_verificacion y su columna en v_accidentes_activos

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-02 18:00:00
"""
import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

VISTA_BASE = """
    SELECT  r.id_robo, r.fecha_hecho, r.id_tipo_robo, t.nombre AS tipo_robo,
            r.id_colonia, c.nombre_oficial AS colonia, r.forma_accion,
            r.estado_colonia, r.origen, r.creado_en, r.actualizado_en{extra}
    FROM    robo_reportado r
    JOIN    tipo_robo t ON t.id_tipo_robo = r.id_tipo_robo
    LEFT JOIN colonia c ON c.id_colonia = r.id_colonia
    WHERE   NOT r.eliminado
"""


def upgrade() -> None:
    op.add_column('robo_reportado', sa.Column('requiere_verificacion', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    # la columna nueva va al final: CREATE OR REPLACE VIEW no permite reordenar y conserva los GRANT
    op.execute("CREATE OR REPLACE VIEW v_accidentes_activos AS" + VISTA_BASE.format(extra=", r.requiere_verificacion"))


def downgrade() -> None:
    # una vista no pierde columnas con REPLACE: se recrea y se devuelve el permiso de 0002
    op.execute("DROP VIEW v_accidentes_activos")
    op.execute("CREATE VIEW v_accidentes_activos AS" + VISTA_BASE.format(extra=""))
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'claude_lector') THEN
                GRANT SELECT ON v_accidentes_activos TO claude_lector;
            END IF;
        END $$
    """)
    op.drop_column('robo_reportado', 'requiere_verificacion')
