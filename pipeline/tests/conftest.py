"""R15: ninguna prueba toca la base real. `config.DATABASE_URL` se reemplaza por TEST_DATABASE_URL y solo se acepta una base `_test`
(`riesgo_robos_test`, que crea scripts/prueba_riesgo.sh). Los tests que escriben lo hacen dentro de una transacción que se deshace."""
import os

import pytest
from sqlalchemy.engine import make_url

from pipeline import config


def validar_url_de_prueba(url: str | None) -> str:
    """Devuelve la URL si apunta a una base cuyo nombre termina en `_test`; si no, RuntimeError."""
    base = make_url(url).database if url else None
    if not base or not base.endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL debe apuntar a una base cuyo nombre termine en _test (p. ej. riesgo_robos_test; "
                           "la crea scripts/prueba_riesgo.sh). Las pruebas no usan la base real.")
    return url


@pytest.fixture(autouse=True)
def base_de_prueba(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "DATABASE_URL", validar_url_de_prueba(os.environ.get("TEST_DATABASE_URL")))
