"""SC-007 R20: pipeline_ml solo puede actualizar version_modelo.es_activa

Antes podía reescribir cualquier columna (métricas, hash, parámetros) de versiones ya registradas. Sigue pudiendo insertar
versiones y activar una; no puede cambiar lo que una versión ya midió.

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-03 20:00:00
"""
from alembic import op

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

ROL = "pipeline_ml"


def upgrade() -> None:
    op.execute(f"REVOKE UPDATE ON version_modelo FROM {ROL}")
    op.execute(f"GRANT UPDATE (es_activa) ON version_modelo TO {ROL}")


def downgrade() -> None:
    op.execute(f"REVOKE UPDATE (es_activa) ON version_modelo FROM {ROL}")
    op.execute(f"GRANT UPDATE ON version_modelo TO {ROL}")
