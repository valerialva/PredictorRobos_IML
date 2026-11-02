"""rol de solo lectura claude_lector (MCP de base de datos)

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-02 12:00:00
"""
import os
import re

from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

ROL = "claude_lector"
# usuario.hash_password queda fuera: solo se concede SELECT por columna
COLUMNAS_USUARIO = "id_usuario, id_rol, correo, nombre_completo, activo, creado_en"


def upgrade() -> None:
    password = os.environ.get("CLAUDE_LECTOR_PASSWORD", "claude_lector_dev")  # solo desarrollo
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{8,64}", password):  # se interpola en el DDL: sin comillas ni espacios
        raise RuntimeError("CLAUDE_LECTOR_PASSWORD: 8-64 caracteres entre letras, digitos, _ . -")
    op.execute(f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROL}') THEN
                CREATE ROLE {ROL} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
            END IF;
        END $$
    """)
    op.execute(f"ALTER ROLE {ROL} PASSWORD '{password}'")
    op.execute(f"ALTER ROLE {ROL} SET default_transaction_read_only = on")
    op.execute(f"GRANT CONNECT ON DATABASE {op.get_bind().engine.url.database} TO {ROL}")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {ROL}")
    op.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {ROL}")  # tablas y v_accidentes_activos
    op.execute(f"REVOKE SELECT ON usuario FROM {ROL}")
    op.execute(f"GRANT SELECT ({COLUMNAS_USUARIO}) ON usuario TO {ROL}")


def downgrade() -> None:
    op.execute(f"DROP OWNED BY {ROL}")
    op.execute(f"DROP ROLE {ROL}")
