"""SC-011: GET /v1/incidencia/resumen (histórico agregado de los últimos días con datos). Base `_test`."""
from fastapi.testclient import TestClient

URL = "/v1/incidencia/resumen"


def test_sin_token_401(cliente: TestClient) -> None:
    assert cliente.get(URL).status_code == 401


def test_ciudad(cliente: TestClient, tokens: dict) -> None:
    r = cliente.get(URL, headers=tokens["MANDO"])  # MANDO también consulta
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["dias"] == 30 and j["id_colonia"] is None
    assert [d["dia"] for d in j["por_dia_semana"]] == [1, 2, 3, 4, 5, 6, 7]
    assert sum(d["conteo"] for d in j["por_dia_semana"]) == j["total"] == sum(t["conteo"] for t in j["por_tipo"])
    assert len(j["top_colonias"]) <= 5
    assert [c["conteo"] for c in j["top_colonias"]] == sorted((c["conteo"] for c in j["top_colonias"]), reverse=True)
    assert j["anterior"] is None and j["posicion"] is None
    assert "calle" not in r.text


def test_colonia(cliente: TestClient, tokens: dict, catalogos: dict) -> None:
    r = cliente.get(URL, params={"id_colonia": catalogos["id_colonia"], "dias": 365}, headers=tokens["MANDO"])
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["top_colonias"] == []
    assert j["anterior"] is not None and 1 <= j["posicion"] <= j["total_colonias"]
    assert sum(d["conteo"] for d in j["por_dia_semana"]) == j["total"]


def test_errores(cliente: TestClient, tokens: dict) -> None:
    assert cliente.get(URL, params={"dias": 0}, headers=tokens["MANDO"]).status_code == 422
    assert cliente.get(URL, params={"dias": 366}, headers=tokens["MANDO"]).status_code == 422
    assert cliente.get(URL, params={"id_colonia": 999999}, headers=tokens["MANDO"]).status_code == 404


def test_hasta_fija_la_ventana(cliente: TestClient, tokens: dict) -> None:
    j = cliente.get(URL, params={"hasta": "2026-02-28", "dias": 28}, headers=tokens["MANDO"]).json()
    assert (j["desde"], j["hasta"]) == ("2026-02-01", "2026-02-28")
