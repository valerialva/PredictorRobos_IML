"""SC-010 L1 (R3): reglas de negocio de la API: sesión y roles, fecha, borrado lógico con motivo, restaurar, historial, sin calle e importación CSV."""
import pytest

CSV = "fecha_hecho,tipo_robo,colonia,forma_accion,calle\n"


def test_sin_token_401(cliente):
    assert cliente.get("/v1/accidentes").status_code == 401


def test_mando_consulta_pero_no_crea(cliente, tokens, catalogos):
    assert cliente.get("/v1/accidentes", headers=tokens["MANDO"]).status_code == 200
    r = cliente.post("/v1/accidentes", headers=tokens["MANDO"], json={
        "fecha_hecho": "2026-01-15", "forma_accion": "SIN_VIOLENCIA", **catalogos})
    assert r.status_code == 403


def test_fecha_futura_422(cliente, tokens, catalogos):
    r = cliente.post("/v1/accidentes", headers=tokens["ANALISTA"], json={
        "fecha_hecho": "2099-01-01", "forma_accion": "SIN_VIOLENCIA", **catalogos})
    assert r.status_code == 422


@pytest.mark.parametrize("campo,valor", [("id_tipo_robo", 999999), ("id_tipo_robo", 99999999999), ("id_colonia", 99999999999)])
def test_id_inexistente_o_fuera_de_rango_422_no_500(cliente, tokens, catalogos, campo, valor):
    """DEF-01: tipo_robo.id_tipo_robo es smallint; un id fuera de rango daba 500."""
    r = cliente.post("/v1/accidentes", headers=tokens["ANALISTA"], json={
        "fecha_hecho": "2026-01-15", "forma_accion": "SIN_VIOLENCIA", **{**catalogos, campo: valor}})
    assert r.status_code == 422, r.text
    assert r.json()["detail"]


def test_errores_de_validacion_en_espanol(cliente, tokens):
    """DEF-02: los 422 de tipo y de largo no salen en inglés."""
    r = cliente.get("/v1/accidentes/abc", headers=tokens["ANALISTA"])
    assert r.status_code == 422 and r.json()["detail"] == "El campo id_robo debe ser un número entero."
    r = cliente.post("/v1/auth/cambiar-password", headers=tokens["ANALISTA"], json={"password_actual": "x", "password_nueva": "corta"})
    assert r.status_code == 422 and r.json()["detail"] == "El campo password_nueva debe tener al menos 8 caracteres."


def test_salida_sin_calle_ni_datos_personales(robo):
    assert not {"calle", "domicilio", "nombre", "telefono"} & robo.keys()


def test_eliminar_exige_motivo_y_rol(cliente, tokens, robo):
    url = f"/v1/accidentes/{robo['id_robo']}"
    assert cliente.delete(url, headers=tokens["ANALISTA"], params={"motivo": "duplicado"}).status_code == 403
    assert cliente.delete(url, headers=tokens["ADMIN_DATOS"]).status_code == 422  # sin motivo
    assert cliente.delete(url, headers=tokens["ADMIN_DATOS"], params={"motivo": "ab"}).status_code == 422  # motivo corto


def test_borrado_logico_restaurar_e_historial(cliente, tokens, robo):
    url = f"/v1/accidentes/{robo['id_robo']}"
    assert cliente.delete(url, headers=tokens["ADMIN_DATOS"], params={"motivo": "registro duplicado"}).status_code == 204
    assert cliente.get(url, headers=tokens["ANALISTA"]).status_code == 404  # sale del listado
    assert cliente.delete(url, headers=tokens["ADMIN_DATOS"], params={"motivo": "registro duplicado"}).status_code == 409
    r = cliente.post(f"{url}/restaurar", headers=tokens["ADMIN_DATOS"])
    assert r.status_code == 200 and r.json()["eliminado"] is False
    acciones = [h["accion"] for h in cliente.get(f"{url}/historial", headers=tokens["ANALISTA"]).json()]
    assert {"CREAR", "ELIMINAR", "RESTAURAR"} <= set(acciones)
    assert cliente.get(f"{url}/historial", headers=tokens["MANDO"]).status_code == 403


def test_modificar_guarda_valor_anterior_y_nuevo(cliente, tokens, robo):
    url = f"/v1/accidentes/{robo['id_robo']}"
    assert cliente.patch(url, headers=tokens["ANALISTA"], json={"forma_accion": "CON_VIOLENCIA"}).status_code == 200
    mod = [h for h in cliente.get(f"{url}/historial", headers=tokens["ANALISTA"]).json() if h["accion"] == "MODIFICAR"][0]
    assert mod["valores_anteriores"]["forma_accion"] == "SIN_VIOLENCIA"
    assert mod["valores_nuevos"]["forma_accion"] == "CON_VIOLENCIA"


def test_importar_csv_reporta_y_no_repite_archivo(cliente, tokens):
    cuerpo = (CSV + "2026-01-10,CASA_HABITACION,Colonia Prueba A,SIN_VIOLENCIA,Calle Secreta 1\n"
                    "2099-01-01,CASA_HABITACION,Colonia Prueba A,SIN_VIOLENCIA,x\n"
                    "2026-01-11,XX,Colonia Prueba A,SIN_VIOLENCIA,x\n").encode()
    h = {**tokens["ADMIN_DATOS"], "Content-Type": "text/csv"}
    r = cliente.post("/v1/accidentes/importar-csv?nombre_archivo=sc010.csv", headers=h, content=cuerpo)
    assert r.status_code in (200, 201), r.text
    d = r.json()
    assert (d["leidas"], d["insertadas"], d["rechazadas"]) == (3, 1, 2)
    assert "calle" in d["columnas_ignoradas"] and "Secreta" not in r.text
    assert cliente.post("/v1/accidentes/importar-csv?nombre_archivo=sc010.csv", headers=h, content=cuerpo).status_code == 409


@pytest.mark.parametrize("ruta", ["/v1/lotes", "/v1/modelos"])
def test_mando_no_ve_lotes_ni_modelos_de_gestion(cliente, tokens, ruta):
    assert cliente.get(ruta, headers=tokens["MANDO"]).status_code == 403
