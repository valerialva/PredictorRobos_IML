"""SC-016 (H08): la API se conecta con rol_aplicacion, que lee y escribe datos pero no puede cambiar el esquema ni reescribir la bitácora."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from app.db import engine


def _intenta(sentencia: str) -> None:
    with engine.connect() as c:
        with pytest.raises(ProgrammingError, match="permission denied|must be owner"):
            c.execute(text(sentencia))
        c.rollback()


def test_la_api_corre_con_rol_aplicacion() -> None:
    with engine.connect() as c:
        assert c.execute(text("SELECT current_user")).scalar() == "rol_aplicacion"


@pytest.mark.parametrize("ddl", [
    "DROP TABLE colonia_alias",
    "CREATE TABLE intruso (id int)",
    "ALTER TABLE colonia ADD COLUMN intruso int",
    "TRUNCATE robo_reportado",
])
def test_no_puede_cambiar_el_esquema_ni_vaciar_tablas(ddl: str) -> None:
    _intenta(ddl)


@pytest.mark.parametrize("sentencia", [
    "UPDATE historial_robo SET motivo = 'x'",
    "DELETE FROM historial_robo",
    "DELETE FROM bitacora_auditoria",
])
def test_la_bitacora_y_el_historial_solo_se_anexan(sentencia: str) -> None:
    _intenta(sentencia)
