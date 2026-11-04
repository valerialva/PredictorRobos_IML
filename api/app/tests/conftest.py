"""SC-010 L1: las pruebas de la API solo corren contra una base `_test` (R15). Se corren con
`docker compose --profile test run --rm api_test python -m pytest app/tests` tras scripts/prueba_riesgo.sh (que crea la base y el seed)."""
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

_base = make_url(os.environ["DATABASE_URL"]).database or ""
if not _base.endswith("_test"):
    raise RuntimeError("DATABASE_URL debe apuntar a una base _test (riesgo_robos_test); las pruebas no tocan la base real.")

from app.main import app  # noqa: E402  (después de validar la base)


@pytest.fixture(scope="session")
def cliente() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="session")
def tokens(cliente: TestClient) -> dict[str, dict[str, str]]:
    pw = os.environ.get("SEED_PASSWORD", "")
    assert pw, "exporta SEED_PASSWORD (la del seed de la base de prueba)"
    salida = {}
    for rol, correo in (("MANDO", "mando"), ("ANALISTA", "analista"), ("ADMIN_DATOS", "admin")):
        r = cliente.post("/v1/auth/login", json={"correo": f"{correo}@ejemplo.mx", "password": pw})
        assert r.status_code == 200, r.text
        salida[rol] = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return salida


@pytest.fixture(scope="session")
def catalogos(cliente: TestClient, tokens: dict) -> dict[str, int]:
    h = tokens["ANALISTA"]
    colonia = cliente.get("/v1/colonias?page_size=1", headers=h).json()["items"][0]["id_colonia"]
    tipo = cliente.get("/v1/tipos-robo", headers=h).json()[0]["id_tipo_robo"]
    return {"id_colonia": colonia, "id_tipo_robo": tipo}


@pytest.fixture()
def robo(cliente: TestClient, tokens: dict, catalogos: dict) -> dict:
    """Un accidente nuevo por prueba (la base de prueba se recrea en cada corrida de prueba_riesgo.sh)."""
    r = cliente.post("/v1/accidentes", headers=tokens["ANALISTA"], json={
        "fecha_hecho": "2026-01-15", "forma_accion": "SIN_VIOLENCIA", **catalogos})
    assert r.status_code == 201, r.text
    return r.json()
