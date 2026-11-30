"""rol_aplicacion: usuario de la API con permisos de datos y sin DDL (SC-016, H08)

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-24 12:00:00

La API (y seed, ETL y carga de ejemplo) se conectan con este rol: leen y escriben datos, pero no crean, alteran
ni borran tablas. Las migraciones siguen corriendo con el dueño de la base (MIGRATIONS_URL).
"""
import os
import re

from alembic import op

revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None

ROL = "rol_aplicacion"
# Tablas que solo se anexan: el rol no puede reescribir ni borrar el registro de lo que pasó.
SOLO_ANEXAR = ("historial_robo", "bitacora_auditoria", "activacion_modelo", "corrida_pipeline")


def upgrade() -> None:
    password = os.environ.get("APP_DB_PASSWORD", "")
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{8,64}", password):  # se interpola en el DDL: sin comillas ni espacios
        raise RuntimeError("APP_DB_PASSWORD: define 8-64 caracteres entre letras, digitos, _ . - en .env")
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
    op.execute(f"REVOKE ALL ON SCHEMA public FROM {ROL}")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {ROL}")  # sin CREATE
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {ROL}")
    op.execute(f"GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {ROL}")
    # Tablas y secuencias que cree una migración futura (las crea el dueño que corre alembic).
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {ROL}")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO {ROL}")
    # La bitácora y los historiales solo se anexan. La tabla alembic_version no es de la aplicación.
    for tabla in SOLO_ANEXAR:
        op.execute(f"""
            DO $$
            BEGIN
                IF to_regclass('public.{tabla}') IS NOT NULL THEN
                    REVOKE UPDATE, DELETE ON {tabla} FROM {ROL};
                END IF;
            END $$
        """)
    op.execute(f"REVOKE ALL ON alembic_version FROM {ROL}")


def downgrade() -> None:
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM {ROL}")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM {ROL}")
    op.execute(f"DROP OWNED BY {ROL}")
    op.execute(f"DROP ROLE {ROL}")
