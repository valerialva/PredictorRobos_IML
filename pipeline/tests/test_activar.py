import pytest
from sqlalchemy import text

from pipeline import activar as ac
from pipeline import predecir as pr
from pipeline.db import crear_engine
from tests.test_predecir import fila_de_version  # noqa: F401  (misma fila de ejemplo)


@pytest.fixture
def conexion():
    with crear_engine().connect() as c:
        transaccion = c.begin()
        yield c
        transaccion.rollback()


def activas(conexion) -> list[int]:
    return [r[0] for r in conexion.execute(text("SELECT id_version_modelo FROM version_modelo WHERE es_activa ORDER BY 1"))]


def test_activar_deja_una_sola_version_activa(conexion) -> None:
    a, _ = pr.registrar_version(conexion, fila_de_version("dia-activar-a"))
    b, _ = pr.registrar_version(conexion, fila_de_version("dia-activar-b") | {"nombre_algoritmo": "POISSON_GLM"})
    assert activas(conexion) == []
    ac.activar(conexion, a)
    assert activas(conexion) == [a]
    ac.activar(conexion, b)
    assert activas(conexion) == [b]  # a vuelve a falso en la misma operación
    ac.activar(conexion, b)
    assert activas(conexion) == [b]  # repetir no cambia nada


def test_activar_una_version_que_no_existe_falla_y_conserva_la_activa(conexion) -> None:
    a, _ = pr.registrar_version(conexion, fila_de_version("dia-activar-c"))
    ac.activar(conexion, a)
    with pytest.raises(LookupError):
        ac.activar(conexion, 999999)
    assert activas(conexion) == [a]  # no se desactivó la anterior
