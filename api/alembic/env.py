import os

from alembic import context
from sqlalchemy import create_engine

from app import models  # noqa: F401  (registra las tablas en Base.metadata)
from app.db import Base

if context.config.config_file_name:
    from logging.config import fileConfig
    fileConfig(context.config.config_file_name)

# Las migraciones corren con el dueño de la base (MIGRATIONS_URL); la aplicación usa DATABASE_URL (rol_aplicacion, SC-016).
url = os.environ.get("MIGRATIONS_URL") or os.environ["DATABASE_URL"]

if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(url).connect() as conexion:
        context.configure(connection=conexion, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
