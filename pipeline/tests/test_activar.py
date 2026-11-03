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
        c.execute(text("UPDATE version_modelo SET es_activa = false"))  # partida limpia; el rollback devuelve las activas de la base de prueba
        yield c
        transaccion.rollback()


def activas(conexion) -> list[int]:
    return [r[0] for r in conexion.execute(text("SELECT id_version_modelo FROM version_modelo WHERE es_activa ORDER BY 1"))]


def test_activar_deja_una_sola_version_activa_por_horizonte(conexion) -> None:
    dia_a, _ = pr.registrar_version(conexion, fila_de_version("dia-activar-a"))
    dia_b, _ = pr.registrar_version(conexion, fila_de_version("dia-activar-b") | {"nombre_algoritmo": "POISSON_GLM"})
    semana, _ = pr.registrar_version(conexion, fila_de_version("sem-activar-a") | {"granularidad": "SEMANA"})
    assert activas(conexion) == []
    ac.activar(conexion, dia_a)
    assert activas(conexion) == [dia_a]
    ac.activar(conexion, semana)
    assert activas(conexion) == [dia_a, semana]  # activar una de semana no apaga la de día
    ac.activar(conexion, dia_b)
    assert activas(conexion) == sorted([dia_b, semana])  # dia_a se apaga en la misma operación; la de semana sigue activa
    ac.activar(conexion, dia_b)
    assert activas(conexion) == sorted([dia_b, semana])  # repetir no cambia nada


def test_activar_una_version_sin_granularidad_falla_y_no_cambia_nada(conexion) -> None:
    sin_horizonte = {k: v for k, v in fila_de_version("dia-activar-sin") .items() if k != "granularidad"}
    id_sin, _ = pr.registrar_version(conexion, sin_horizonte)
    dia, _ = pr.registrar_version(conexion, fila_de_version("dia-activar-d"))
    ac.activar(conexion, dia)
    with pytest.raises(ValueError, match="granularidad"):
        ac.activar(conexion, id_sin)
    assert activas(conexion) == [dia]


def test_activar_una_version_que_no_existe_falla_y_conserva_la_activa(conexion) -> None:
    a, _ = pr.registrar_version(conexion, fila_de_version("dia-activar-c"))
    ac.activar(conexion, a)
    with pytest.raises(LookupError):
        ac.activar(conexion, 999999)
    assert activas(conexion) == [a]  # no se desactivó la anterior
