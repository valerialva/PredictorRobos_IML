"""SC-013: 401 sin sesión, 403 sin permiso, Swagger solo en desarrollo y cabeceras de seguridad de la API."""
import importlib

import pytest
from fastapi.testclient import TestClient

import app.main as principal

RUTAS_PROTEGIDAS = [
    ("GET", "/v1/accidentes"),
    ("POST", "/v1/accidentes"),
    ("PATCH", "/v1/accidentes/1"),
    ("DELETE", "/v1/accidentes/1"),
    ("POST", "/v1/accidentes/1/restaurar"),
    ("GET", "/v1/accidentes/1/historial"),
    ("POST", "/v1/accidentes/importar-csv"),
    ("GET", "/v1/lotes"),
    ("GET", "/v1/colonias"),
    ("POST", "/v1/colonias"),
    ("GET", "/v1/riesgo/ranking"),
    ("GET", "/v1/modelos"),
    ("POST", "/v1/modelos/activar"),
    ("GET", "/v1/auth/me"),
]


@pytest.mark.parametrize("metodo,ruta", RUTAS_PROTEGIDAS)
def test_sin_sesion_401(cliente: TestClient, metodo: str, ruta: str) -> None:
    assert cliente.request(metodo, ruta).status_code == 401


@pytest.mark.parametrize("encabezado", ["Bearer no-es-un-jwt", "Basic abc", "Bearer "])
def test_token_invalido_401(cliente: TestClient, encabezado: str) -> None:
    assert cliente.get("/v1/accidentes", headers={"Authorization": encabezado}).status_code == 401


@pytest.mark.parametrize("rol,metodo,ruta,cuerpo", [
    ("MANDO", "POST", "/v1/accidentes", {}),
    ("MANDO", "PATCH", "/v1/accidentes/1", {}),
    ("MANDO", "DELETE", "/v1/accidentes/1", {"motivo": "prueba"}),
    ("MANDO", "POST", "/v1/colonias", {}),
    ("ANALISTA", "DELETE", "/v1/accidentes/1", {"motivo": "prueba"}),
    ("ANALISTA", "POST", "/v1/accidentes/1/restaurar", None),
    ("ANALISTA", "POST", "/v1/colonias", {}),
    ("ANALISTA", "POST", "/v1/modelos/activar", {"id_corrida": 1, "motivo": "prueba"}),
])
def test_sin_permiso_403(cliente: TestClient, tokens: dict, rol: str, metodo: str, ruta: str, cuerpo: dict | None) -> None:
    r = cliente.request(metodo, ruta, headers=tokens[rol], json=cuerpo)
    assert r.status_code == 403, r.text


def test_cabeceras_de_seguridad(cliente: TestClient) -> None:
    r = cliente.get("/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Cross-Origin-Resource-Policy"] == "same-origin"


@pytest.fixture()
def recargar_main(monkeypatch: pytest.MonkeyPatch):
    """Recarga app.main con otro ENTORNO y la deja como estaba al terminar."""
    def _con(entorno: str | None):
        if entorno is None:
            monkeypatch.delenv("ENTORNO", raising=False)
        else:
            monkeypatch.setenv("ENTORNO", entorno)
        return importlib.reload(principal).app
    yield _con
    monkeypatch.undo()
    importlib.reload(principal)


@pytest.mark.parametrize("entorno", [None, "produccion"])
def test_sin_swagger_fuera_de_desarrollo(recargar_main, entorno: str | None) -> None:
    c = TestClient(recargar_main(entorno))
    for ruta in ("/docs", "/redoc", "/openapi.json"):
        assert c.get(ruta).status_code == 404, ruta


def test_swagger_en_desarrollo(recargar_main) -> None:
    c = TestClient(recargar_main("desarrollo"))
    assert c.get("/docs").status_code == 200
    assert c.get("/openapi.json").status_code == 200
