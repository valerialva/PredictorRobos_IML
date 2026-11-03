"""SC-008 L6 (migración 0008): registro de todas las corridas del pipeline, lectura de coordenadas y columnas nuevas de version_modelo."""
import pandas as pd
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from pipeline import config, corridas, vecindad
from pipeline import predecir as pr
from pipeline.db import crear_engine
from tests.test_predecir import conexion, fila_de_version  # noqa: F401  (conexion: fixture con rollback)


def ultima(conexion) -> dict:
    return dict(conexion.execute(text("SELECT * FROM corrida_pipeline ORDER BY id_corrida DESC LIMIT 1")).mappings().one())


# ---------- el registro ----------
def test_una_corrida_que_termina_bien_deja_su_fila(conexion) -> None:
    with corridas.registrar("MODELOS", "dia", (2, 7), {"candidatos": ["HGB"]}, conexion=conexion) as c:
        c.update(hash_dataset="a" * 64, hash_algoritmo=2, corte="2026-08-31", resultado={"avanza": None})
    fila = ultima(conexion)
    assert (fila["modulo"], fila["granularidad"], fila["grupo_horizonte"], fila["estado"], fila["error"]) == ("MODELOS", "DIA", "2-7", "OK", None)
    assert fila["hash_dataset"] == "a" * 64 and fila["hash_algoritmo"] == 2 and fila["semilla"] == config.SEMILLA and str(fila["corte"]) == "2026-08-31"
    assert fila["parametros"] == {"candidatos": ["HGB"]} and fila["resultado"] == {"avanza": None} and fila["terminada_en"] >= fila["iniciada_en"]


def test_una_corrida_que_falla_deja_su_fila_con_el_error_y_lo_relanza(conexion) -> None:
    with pytest.raises(ValueError, match="no hay registros"):
        with corridas.registrar("PANEL", "semana", conexion=conexion) as c:
            c["hash_dataset"] = "b" * 64
            raise ValueError("no hay registros VALIDADA")
    fila = ultima(conexion)
    assert fila["modulo"] == "PANEL" and fila["granularidad"] == "SEMANA" and fila["grupo_horizonte"] is None and fila["estado"] == "ERROR"
    assert "ValueError" in fila["error"] and "no hay registros" in fila["error"] and fila["hash_dataset"] == "b" * 64


def test_los_nan_y_los_tipos_de_numpy_del_resultado_se_guardan_como_json_valido(conexion) -> None:
    import numpy as np
    with corridas.registrar("EVALUAR", "dia", conexion=conexion) as c:
        c["resultado"] = {"recall": float("nan"), "n": np.int64(3), "por_k": {"10": np.float64(0.5), "20": float("inf")}, "lista": [np.float64("nan"), 1]}
    assert ultima(conexion)["resultado"] == {"recall": None, "n": 3, "por_k": {"10": 0.5, "20": None}, "lista": [None, 1]}


def test_sin_granularidad_ni_grupo_se_guardan_nulos(conexion) -> None:
    with corridas.registrar("DIAGNOSTICO", conexion=conexion):
        pass
    fila = ultima(conexion)
    assert fila["granularidad"] is None and fila["grupo_horizonte"] is None and fila["estado"] == "OK"


def test_la_corrida_queda_aunque_su_transaccion_de_trabajo_se_deshaga() -> None:
    """Sin `conexion`, el registro va en una conexión propia que confirma: una corrida que revierte su trabajo igual queda anotada.
    (La fila se queda en la base de prueba: pipeline_ml no puede borrarla.)"""
    with crear_engine().connect() as lector:
        antes = lector.execute(text("SELECT count(*) FROM corrida_pipeline")).scalar_one()
    with crear_engine().connect() as trabajo:
        transaccion = trabajo.begin()
        with pytest.raises(RuntimeError):
            with corridas.registrar("PREDECIR", "dia"):
                raise RuntimeError("falló a media corrida")
        transaccion.rollback()
    with crear_engine().connect() as lector:
        assert lector.execute(text("SELECT count(*) FROM corrida_pipeline")).scalar_one() == antes + 1
        assert lector.execute(text("SELECT estado FROM corrida_pipeline ORDER BY id_corrida DESC LIMIT 1")).scalar_one() == "ERROR"


@pytest.mark.parametrize("modulo", ["PANEL", "DIAGNOSTICO", "REPORTE", "EVALUAR", "MODELOS", "PREDECIR"])
def test_los_seis_modulos_se_pueden_registrar(conexion, modulo: str) -> None:
    with corridas.registrar(modulo, conexion=conexion):
        pass
    assert ultima(conexion)["modulo"] == modulo


def test_modulo_desconocido_no_se_registra(conexion) -> None:
    with pytest.raises(ValueError):
        with corridas.registrar("OTRO", conexion=conexion):
            pass


# ---------- el registro no se reescribe ----------
@pytest.mark.parametrize("sql", ["UPDATE corrida_pipeline SET estado = 'OK'", "DELETE FROM corrida_pipeline", "TRUNCATE corrida_pipeline"])
def test_pipeline_ml_no_puede_cambiar_ni_borrar_las_corridas(conexion, sql: str) -> None:
    with corridas.registrar("PANEL", conexion=conexion):
        pass
    with pytest.raises(DBAPIError, match="permission denied"):
        with conexion.begin_nested():
            conexion.execute(text(sql))


def test_la_base_rechaza_estados_y_granularidades_invalidas(conexion) -> None:
    for columnas, valores in (("modulo, estado", "'PANEL', 'TAL'"), ("modulo, estado, granularidad", "'PANEL', 'OK', 'MES'"), ("modulo, estado", "'XX', 'OK'")):
        with pytest.raises(IntegrityError):
            with conexion.begin_nested():
                conexion.execute(text(f"INSERT INTO corrida_pipeline ({columnas}) VALUES ({valores})"))


# ---------- coordenadas para la vecindad ----------
def test_pipeline_ml_lee_coordenadas_de_la_vista_y_no_de_colonia(conexion) -> None:
    df = vecindad.leer_coordenadas(conexion)
    assert list(df.columns) == ["id_colonia", "latitud", "longitud"] and len(df) >= 1 and df.notna().all().all()
    with pytest.raises(DBAPIError, match="permission denied"):
        with conexion.begin_nested():
            conexion.execute(text("SELECT nombre_oficial FROM colonia"))


def test_las_coordenadas_alimentan_los_vecinos(conexion) -> None:
    df = vecindad.leer_coordenadas(conexion)
    v = vecindad.vecinos(df, k=2)
    assert set(v) == set(df["id_colonia"]) and all(len(x) <= 2 and c not in x for c, x in v.items())


# ---------- version_modelo ----------
def test_version_modelo_guarda_el_hash_completo_y_el_grupo_de_horizonte(conexion) -> None:
    fila = fila_de_version("dia-l6-1") | {"version_dataset": "h" * 64, "horizonte_min": 2, "horizonte_max": 7}
    id_version, _ = pr.registrar_version(conexion, fila)
    leida = conexion.execute(text("SELECT version_dataset, horizonte_min, horizonte_max FROM version_modelo WHERE id_version_modelo = :i"), {"i": id_version}).one()
    assert leida.version_dataset == "h" * 64 and (leida.horizonte_min, leida.horizonte_max) == (2, 7)


def test_el_grupo_de_horizonte_debe_ser_un_rango(conexion) -> None:
    with pytest.raises(IntegrityError):
        pr.registrar_version(conexion, fila_de_version("dia-l6-2") | {"horizonte_min": 7, "horizonte_max": 2})


# ---------- cada módulo registra su corrida (con la base de prueba: sale bien o falla, pero queda anotada) ----------
@pytest.mark.parametrize("modulo,nombre,argv", [("panel", "PANEL", ["--granularidad", "dia"]), ("evaluar", "EVALUAR", ["--granularidad", "semana"]),
                                                 ("diagnostico", "DIAGNOSTICO", []), ("reporte", "REPORTE", [])])
def test_cada_modulo_deja_su_corrida(monkeypatch: pytest.MonkeyPatch, tmp_path, modulo: str, nombre: str, argv: list[str]) -> None:
    import importlib
    import sys
    monkeypatch.setattr(config, "REPORTES", tmp_path)  # lo que escriban los reportes no toca docs/ml
    monkeypatch.setattr(sys, "argv", [modulo, *argv])
    with crear_engine().connect() as c:
        antes = c.execute(text("SELECT count(*) FROM corrida_pipeline WHERE modulo = :m"), {"m": nombre}).scalar_one()
    try:
        importlib.import_module(f"pipeline.{modulo}").main()
    except Exception:  # noqa: BLE001  (con pocos datos de prueba puede fallar: la corrida queda como ERROR)
        pass
    with crear_engine().connect() as c:
        despues = c.execute(text("SELECT count(*) FROM corrida_pipeline WHERE modulo = :m"), {"m": nombre}).scalar_one()
    assert despues == antes + 1
