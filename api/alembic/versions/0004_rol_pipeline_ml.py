"""rol pipeline_ml: permisos mínimos del pipeline de ML por lotes

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-02 23:00:00
"""
import os
import re

from alembic import op

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None

ROL = "pipeline_ml"


def upgrade() -> None:
    password = os.environ.get("PIPELINE_ML_PASSWORD", "")
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{8,64}", password):  # se interpola en el DDL: sin comillas ni espacios
        raise RuntimeError("PIPELINE_ML_PASSWORD: define 8-64 caracteres entre letras, digitos, _ . - en .env")
    op.execute(f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROL}') THEN
                CREATE ROLE {ROL} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
            END IF;
        END $$
    """)
    op.execute(f"ALTER ROLE {ROL} PASSWORD '{password}'")
    op.execute(f"GRANT CONNECT ON DATABASE {op.get_bind().engine.url.database} TO {ROL}")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {ROL}")
    # Lee solo la vista (corre con los permisos de su dueño); sin DELETE: las corridas repetidas hacen upsert
    op.execute(f"GRANT SELECT ON v_accidentes_activos TO {ROL}")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON version_modelo, prediccion_riesgo TO {ROL}")


def downgrade() -> None:
    op.execute(f"DROP OWNED BY {ROL}")
    op.execute(f"DROP ROLE {ROL}")
