"""Predicciones y versión de modelo (docs/ml/reporte_final.md): índice 0 a 100, niveles, tabla y registro en la BD."""
import json

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import text

from pipeline import baseline as bl
from pipeline import config
from pipeline import evaluar as ev
from pipeline import modelos
from pipeline import predecir as pr
from pipeline.db import crear_engine
from pipeline.etiqueta import etiquetar
from pipeline.variables import agregar_largas, construir_variables, descartar_sin_historia


# ---------- índice 0 a 100 y niveles ----------
def test_el_indice_va_de_0_a_100_cuando_no_hay_empates() -> None:
    indice = pr.indice_riesgo(pd.Series(np.arange(101, dtype=float)))  # 101 colonias con puntajes distintos
    assert indice.tolist() == list(range(101)) and indice.dtype.kind == "i"  # el menor, 0; el mayor, 100


def test_los_empatados_reciben_el_indice_mas_bajo_del_grupo() -> None:
    # N = 5, indice = piso(100 * colonias con puntaje menor / (N - 1))
    assert pr.indice_riesgo(pd.Series([0.0, 0.0, 0.0, 1.0, 2.0])).tolist() == [0, 0, 0, 75, 100]  # los tres empatados en 0
    assert pr.indice_riesgo(pd.Series([0.0, 1.0, 2.0, 2.0, 2.0])).tolist() == [0, 25, 50, 50, 50]  # empate arriba: 50, no 100
    assert pr.indice_riesgo(pd.Series([3.0] * 5)).tolist() == [0] * 5


def test_el_indice_se_calcula_dentro_de_cada_periodo() -> None:
    datos = pd.DataFrame({"periodo": [pd.Timestamp("2026-01-05")] * 3 + [pd.Timestamp("2026-01-06")] * 3,
                          "puntaje": [1.0, 2.0, 3.0, 30.0, 10.0, 20.0]})
    assert pr.indices_por_periodo(datos).tolist() == [0, 50, 100, 100, 0, 50]


@pytest.mark.parametrize("indice,nivel", [(0, "BAJO"), (29, "BAJO"), (30, "MODERADO"), (55, "MODERADO"), (56, "ALTO"),
                                          (70, "ALTO"), (71, "MUY_ALTO"), (100, "MUY_ALTO")])
def test_niveles_del_plan(indice: int, nivel: str) -> None:
    assert pr.nivel_prioridad(indice) == nivel


# ---------- datos sintéticos ----------
def periodos(granularidad: str) -> pd.Series:
    if granularidad == "dia":
        return pd.Series(pd.date_range("2020-01-01", "2026-08-31", freq="D"))
    return pd.Series(pd.date_range("2020-01-06", "2026-08-24", freq="7D"))  # lunes


def panel_sintetico(granularidad: str, ids: list[int] | None = None, colonias: int = 30) -> pd.DataFrame:
    """`ids`: colonias reales de la base, para las pruebas que escriben (la llave foránea las exige)."""
    p = periodos(granularidad)
    malla = pd.MultiIndex.from_product([ids or range(1, colonias + 1), p], names=["id_colonia", "periodo"]).to_frame(index=False)
    return etiquetar(malla.assign(robos=np.random.default_rng(0).poisson(np.repeat(np.linspace(0.05, 1.5, colonias), len(p)))), granularidad)


# ---------- el periodo siguiente a los datos ----------
@pytest.mark.parametrize("granularidad,siguiente", [("dia", "2026-09-01"), ("semana", "2026-08-31")])
def test_ampliar_panel_agrega_el_periodo_siguiente_y_nunca_usa_su_conteo(granularidad: str, siguiente: str) -> None:
    panel = panel_sintetico(granularidad)
    ampliado = pr.ampliar_panel(panel, granularidad)
    assert ampliado["periodo"].max() == pd.Timestamp(siguiente) and len(ampliado) == len(panel) + panel["id_colonia"].nunique()
    sin_relleno = construir_variables(ampliado, granularidad)
    con_otro = construir_variables(ampliado.assign(robos=np.where(ampliado["periodo"] == pd.Timestamp(siguiente), 99, ampliado["robos"])), granularidad)
    columnas = [c for c in sin_relleno.columns if c not in ("robos", "etiqueta")]
    pd.testing.assert_frame_equal(sin_relleno[columnas], con_otro[columnas])  # el conteo de relleno no entra en ninguna variable


@pytest.mark.parametrize("granularidad,cuantos", [("dia", 243 + 1), ("semana", 34 + 1)])
def test_se_predice_la_prueba_y_el_periodo_siguiente(granularidad: str, cuantos: int) -> None:
    lista = pr.periodos_a_predecir(pr.ampliar_panel(panel_sintetico(granularidad), granularidad), granularidad)
    assert len(lista) == cuantos and lista[0] == pd.Timestamp("2026-01-01" if granularidad == "dia" else "2026-01-05")
    assert lista == sorted(set(lista))


# ---------- tabla de predicciones ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_la_tabla_de_predicciones_trae_indice_nivel_posicion_y_top_k(granularidad: str) -> None:
    panel = pr.ampliar_panel(panel_sintetico(granularidad), granularidad)
    variables = construir_variables(panel, granularidad)
    elegidas = variables[variables["periodo"].isin(pr.periodos_a_predecir(panel, granularidad))]
    puntaje = elegidas["rezago_1"].astype(float) + elegidas["id_colonia"] * 1e-6  # puntajes distintos
    t = pr.tabla_predicciones(elegidas, puntaje, granularidad, id_version=7)
    assert list(t.columns) == ["id_version_modelo", "id_colonia", "fecha_objetivo", "horizonte", "score_riesgo", "puntaje",
                               "nivel_prioridad", "posicion_ranking", "en_top_k", "pasos"] and (t["pasos"] == 1).all()  # 0010: pasos
    assert (t["horizonte"] == ("DIA" if granularidad == "dia" else "SEMANA")).all() and (t["id_version_modelo"] == 7).all()
    assert not t.duplicated(["id_colonia", "fecha_objetivo"]).any()
    for _, g in t.groupby("fecha_objetivo"):
        assert sorted(g["posicion_ranking"]) == list(range(1, len(g) + 1))  # 1..N sin repetir
        assert g["en_top_k"].sum() == config.K_TOP and g.loc[g["posicion_ranking"] <= config.K_TOP, "en_top_k"].all()
        assert g["score_riesgo"].between(0, 100).all() and g["score_riesgo"].max() == 100 and g["score_riesgo"].min() == 0
    assert (t["nivel_prioridad"] == t["score_riesgo"].map(pr.nivel_prioridad)).all()
    assert np.allclose(t["puntaje"], puntaje.to_numpy())


# ---------- identificador de la versión ----------
def test_el_identificador_es_estable_y_cambia_con_cualquier_ingrediente() -> None:
    base = pr.identificador("a" * 64, "HGB", {"max_iter": 100}, "dia")
    assert base == pr.identificador("a" * 64, "HGB", {"max_iter": 100}, "dia") and len(base) <= 20  # version_modelo.version: 20
    for otro in (pr.identificador("b" * 64, "HGB", {"max_iter": 100}, "dia"), pr.identificador("a" * 64, "POISSON", {"max_iter": 100}, "dia"),
                 pr.identificador("a" * 64, "HGB", {"max_iter": 300}, "dia"), pr.identificador("a" * 64, "HGB", {"max_iter": 100}, "semana")):
        assert otro != base
    assert pr.identificador("a" * 64, "HGB", {"b": 1, "a": 2}, "dia") == pr.identificador("a" * 64, "HGB", {"a": 2, "b": 1}, "dia")


# ---------- la prueba se mide una sola vez ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_evaluar_prueba_entrena_con_2020_a_2025_y_evalua_solo_2026(granularidad: str) -> None:
    panel = panel_sintetico(granularidad)
    variables = descartar_sin_historia(agregar_largas(bl.agregar_baselines(construir_variables(panel, granularidad), panel, granularidad), panel, granularidad), granularidad)[0]
    vistos = {}

    def espia(entrenamiento: pd.DataFrame, evaluado: pd.DataFrame) -> pd.Series:
        vistos.update(entrenamiento=entrenamiento, evaluado=evaluado)
        return evaluado["baseline_media_movil"]

    with pytest.raises(ValueError, match="confirmad"):
        ev.evaluar_prueba(variables, granularidad, {"BASE": espia}, {"BASE": 0.5})  # sin confirmar no se mide
    r = ev.evaluar_prueba(variables, granularidad, {"BASE": espia}, {"BASE": 0.5}, confirmado=True)["BASE"]
    assert vistos["entrenamiento"]["periodo"].max() >= pd.Timestamp("2025-12-29") and vistos["entrenamiento"]["periodo"].max() < pd.Timestamp("2026-01-01")
    assert vistos["evaluado"]["periodo"].between("2026-01-01", "2026-08-31").all()
    assert r["umbral"] == 0.5 and 0 <= r["f1"] <= 1  # el umbral viene de validación, no se vuelve a elegir
    assert r["por_mes"].index.tolist() == [f"2026-{m:02d}" for m in range(1, 9)] and r["por_trimestre"].index.tolist() == ["2026-T1", "2026-T2", "2026-T3"]


def test_una_version_con_metricas_de_prueba_no_se_vuelve_a_evaluar() -> None:
    assert pr.necesita_evaluar_prueba(None)  # versión nueva
    assert pr.necesita_evaluar_prueba({"metricas_prueba": None})  # existe pero nunca se evaluó
    assert not pr.necesita_evaluar_prueba({"metricas_prueba": {"recall_at_20": 0.1}})


# ---------- registro en la BD (en una transacción que se deshace) ----------
@pytest.fixture
def conexion():
    with crear_engine().connect() as c:
        transaccion = c.begin()
        yield c
        transaccion.rollback()  # nada de lo que prueban estos tests queda en la base


def fila_de_version(version: str = "dia-prueba-1") -> dict:
    return {"nombre_algoritmo": "HIST_GRADIENT_BOOSTING", "version": version, "version_dataset": "h" * 30, "variables_usadas": ["rezago_1"],
            "hiperparametros": {"max_iter": 100, "hash_dataset": "h" * 64}, "periodo_eval_inicio": "2026-01-01", "periodo_eval_fin": "2026-08-31",
            "k_evaluacion": 20, "recall_at_k": 0.15, "precision_at_k": 0.1, "f1_score": 0.12, "pr_auc": 0.05, "supera_baseline": False,
            "fecha_corte_datos": "2026-08-31", "metricas_validacion": {"recall_at_20": 0.14}, "metricas_prueba": {"recall_at_20": 0.15},
            "granularidad": "DIA"}


def test_registrar_version_nueva_y_reutilizar_la_existente(conexion) -> None:
    id1, creada1 = pr.registrar_version(conexion, fila_de_version())
    id2, creada2 = pr.registrar_version(conexion, fila_de_version())
    assert creada1 and not creada2 and id1 == id2
    fila = conexion.execute(text("SELECT es_activa, granularidad, metricas_prueba, fecha_corte_datos::text, hiperparametros FROM version_modelo "
                                 "WHERE id_version_modelo = :i"), {"i": id1}).one()
    assert fila.es_activa is False and fila.granularidad == "DIA" and fila.metricas_prueba == {"recall_at_20": 0.15}
    assert fila.fecha_corte_datos == "2026-08-31" and fila.hiperparametros["hash_dataset"] == "h" * 64
    assert pr.leer_version(conexion, "HIST_GRADIENT_BOOSTING", "dia-prueba-1")["id_version_modelo"] == id1


def test_guardar_predicciones_dos_veces_no_duplica_y_actualiza(conexion) -> None:
    id_version, _ = pr.registrar_version(conexion, fila_de_version("dia-prueba-2"))
    colonias = [r[0] for r in conexion.execute(text("SELECT DISTINCT id_colonia FROM v_accidentes_activos WHERE id_colonia IS NOT NULL LIMIT 3"))]
    tabla = pd.DataFrame({"id_version_modelo": id_version, "id_colonia": colonias * 2,
                          "fecha_objetivo": [pd.Timestamp("2026-09-01")] * 3 + [pd.Timestamp("2026-09-02")] * 3, "horizonte": "DIA",
                          "score_riesgo": [0, 50, 100] * 2, "puntaje": [0.1, 0.2, 0.3] * 2, "nivel_prioridad": ["BAJO", "MODERADO", "MUY_ALTO"] * 2,
                          "posicion_ranking": [3, 2, 1] * 2, "en_top_k": [False, False, True] * 2, "pasos": 1})
    pr.guardar_predicciones(conexion, tabla)
    pr.guardar_predicciones(conexion, tabla.assign(puntaje=tabla["puntaje"] + 1, score_riesgo=100))
    cuenta, maximo = conexion.execute(text("SELECT count(*), max(puntaje) FROM prediccion_riesgo WHERE id_version_modelo = :i"), {"i": id_version}).one()
    assert cuenta == 6 and maximo == pytest.approx(1.3)  # 6 filas y los valores de la segunda corrida


# ---------- de punta a punta con datos sintéticos (en una transacción que se deshace) ----------
@pytest.mark.parametrize("granularidad,esperados", [("dia", (244, "2026-01-01", "2026-09-01")), ("semana", (35, "2026-01-05", "2026-08-31"))])
@pytest.mark.parametrize("nombre,parametros", [("MEDIA_MOVIL", {}), ("POISSON", {"alpha": 0.1})])
def test_ejecutar_registra_la_version_escribe_predicciones_y_repetir_no_duplica(conexion, tmp_path, monkeypatch, nombre, parametros, granularidad, esperados) -> None:
    periodos_esperados, primero, ultimo = esperados
    if granularidad == "semana" and nombre == "MEDIA_MOVIL":
        nombre = "MEDIA_MOVIL_4"
    ids = [r[0] for r in conexion.execute(text("SELECT DISTINCT id_colonia FROM v_accidentes_activos WHERE id_colonia IS NOT NULL ORDER BY 1 LIMIT 30"))]
    n = len(ids)  # las que tenga la base de prueba (R15): el test no supone cuántas colonias reales hay
    assert n >= 2
    panel = panel_sintetico(granularidad, ids, n)
    llamadas = []
    original = ev.evaluar_prueba
    monkeypatch.setattr(ev, "evaluar_prueba", lambda *a, **k: (llamadas.append(1), original(*a, **k))[1])
    oficial = {"modelo": nombre, "parametros": parametros}

    r1 = pr.ejecutar(conexion, panel, granularidad, oficial, "2026-08-31", tmp_path)
    assert r1["creada"] and r1["filas"] == periodos_esperados * n and len(llamadas) == 1
    version = pr.leer_version(conexion, r1["nombre_algoritmo"], r1["version"])
    assert version["es_activa"] is False and version["granularidad"] == pr.HORIZONTE[granularidad] and str(version["fecha_corte_datos"]) == "2026-08-31"
    assert version["metricas_prueba"] is not None and version["metricas_validacion"] is not None
    assert len(version["hiperparametros"]["hash_dataset"]) == 64 and version["version_dataset"] == version["hiperparametros"]["hash_dataset"]  # 0008: version_dataset guarda el hash completo
    cuenta, desde, hasta, niveles = conexion.execute(text(
        "SELECT count(*), min(fecha_objetivo)::text, max(fecha_objetivo)::text, count(DISTINCT nivel_prioridad) FROM prediccion_riesgo "
        "WHERE id_version_modelo = :i"), {"i": r1["id_version_modelo"]}).one()
    assert (cuenta, desde, hasta) == (periodos_esperados * n, primero, ultimo) and niveles >= 2
    archivos = sorted(p.name for p in tmp_path.iterdir() if p.suffix == ".joblib")
    assert archivos == ([] if nombre.startswith("MEDIA_MOVIL") else [modelos.ruta_artefacto(tmp_path, granularidad, nombre, version["hiperparametros"]["hash_dataset"], parametros).name])

    r2 = pr.ejecutar(conexion, panel, granularidad, oficial, "2026-08-31", tmp_path)  # repetir la corrida
    assert not r2["creada"] and r2["id_version_modelo"] == r1["id_version_modelo"] and len(llamadas) == 1  # no se vuelve a medir la prueba
    assert conexion.execute(text("SELECT count(*) FROM prediccion_riesgo WHERE id_version_modelo = :i"), {"i": r1["id_version_modelo"]}).scalar() == cuenta
    assert conexion.execute(text("SELECT count(*) FROM version_modelo WHERE nombre_algoritmo = :n AND version = :v"), {"n": r1["nombre_algoritmo"], "v": r1["version"]}).scalar() == 1
