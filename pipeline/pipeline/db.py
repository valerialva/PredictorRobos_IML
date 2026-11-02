from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from . import config


def crear_engine() -> Engine:
    """Engine del rol pipeline_ml: lee v_accidentes_activos y escribe version_modelo y prediccion_riesgo."""
    if not config.DATABASE_URL:
        raise RuntimeError("DATABASE_URL no está definida")
    return create_engine(config.DATABASE_URL, pool_pre_ping=True)
