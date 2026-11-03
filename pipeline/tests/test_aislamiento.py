"""R15: las pruebas nunca tocan la base real; solo una base cuyo nombre termina en `_test`."""
import pytest
from sqlalchemy.engine import make_url

from pipeline import config
from pipeline.db import crear_engine
from tests.conftest import validar_url_de_prueba


def test_las_pruebas_corren_contra_una_base_de_prueba() -> None:
    assert make_url(config.DATABASE_URL).database.endswith("_test")
    assert make_url(str(crear_engine().url)).database.endswith("_test")


@pytest.mark.parametrize("url", [
    "postgresql+psycopg://u:p@db:5432/riesgo_robos",
    "postgresql+psycopg://u:p@db:5432/test_riesgo",
    "postgresql+psycopg://u:p@db:5432/",
    "",
    None,
])
def test_la_guarda_rechaza_lo_que_no_es_una_base_de_prueba(url) -> None:
    with pytest.raises(RuntimeError, match="_test"):
        validar_url_de_prueba(url)


def test_la_guarda_acepta_una_base_de_prueba() -> None:
    url = "postgresql+psycopg://u:p@db:5432/riesgo_robos_test"
    assert validar_url_de_prueba(url) == url
