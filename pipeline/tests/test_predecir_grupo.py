"""SC-008 L8 (migración 0010): predecir por grupo de horizonte; las predicciones llevan `pasos` y las del grupo salen del último dato."""
import numpy as np
import pandas as pd
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from pipeline import baseline as bl
from pipeline import config, horizonte, modelos
from pipeline import predecir as pr
from pipeline.variables import construir_variables
from tests.test_predecir import conexion, fila_de_version, panel_sintetico  # noqa: F401  (conexion: fixture con rollback)

PASO = {"dia": pd.Timedelta(days=1), "semana": pd.Timedelta(days=7)}
GRUPO = {"dia": (2, 4), "semana": (2, 3)}


# ---------- el panel hacia adelante ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_ampliar_panel_agrega_varios_periodos_con_relleno_en_cero(granularidad: str) -> None:
    panel = panel_sintetico(granularidad, colonias=3)
    ampliado = pr.ampliar_panel(panel, granularidad, 5)
    nuevos = ampliado[ampliado["periodo"] > panel["periodo"].max()]
    assert nuevos["periodo"].nunique() == 5 and len(nuevos) == 5 * 3 and (nuevos["robos"] == 0).all()
    assert nuevos["periodo"].max() == panel["periodo"].max() + 5 * PASO[granularidad]
    pd.testing.assert_frame_equal(pr.ampliar_panel(panel, granularidad), pr.ampliar_panel(panel, granularidad, 1))  # con 1 es lo de siempre


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_futuro_del_grupo_trae_un_periodo_por_paso_con_las_variables_de_ese_origen(granularidad: str) -> None:
    panel = panel_sintetico(granularidad, colonias=4)
    a, b = GRUPO[granularidad]
    futuro = pr.futuro_del_grupo(panel, granularidad, (a, b))
    ultimo = panel["periodo"].max()
    assert sorted(futuro["pasos"].unique()) == list(range(a, b + 1)) and len(futuro) == 4 * (b - a + 1)
    assert (futuro["periodo"] == ultimo + futuro["pasos"] * PASO[granularidad]).all()  # el objetivo es C + h
    ampliado = pr.ampliar_panel(panel, granularidad, b)
    for h in range(a, b + 1):  # igual que con el panel completo (la cola que se usa alcanza para todas las ventanas)
        completo = bl.agregar_baselines(construir_variables(ampliado, granularidad, h), ampliado, granularidad, h)
        completo = completo[completo["periodo"] == ultimo + h * PASO[granularidad]].reset_index(drop=True)
        propio = futuro[futuro["pasos"] == h].drop(columns="pasos").reset_index(drop=True)
        pd.testing.assert_frame_equal(propio[completo.columns], completo)


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_futuro_del_grupo_no_ve_nada_posterior_al_ultimo_dato(granularidad: str) -> None:
    panel = panel_sintetico(granularidad, colonias=3)
    columnas = ["rezago_1", "suma_" + str(config.VENTANAS[granularidad][0]), "baseline_media_movil"]
    a = pr.futuro_del_grupo(panel, granularidad, GRUPO[granularidad])
    b = pr.futuro_del_grupo(panel.assign(etiqueta=1), granularidad, GRUPO[granularidad])  # la etiqueta del panel no es un dato del futuro
    pd.testing.assert_frame_equal(a[columnas].reset_index(drop=True), b[columnas].reset_index(drop=True))


# ---------- tabla, identificador y archivos ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_la_tabla_trae_los_pasos_del_grupo(granularidad: str) -> None:
    panel = panel_sintetico(granularidad, colonias=30)
    futuro = pr.futuro_del_grupo(panel, granularidad, GRUPO[granularidad])
    t = pr.tabla_predicciones(futuro, futuro["rezago_1"].astype(float) + futuro["id_colonia"] * 1e-6, granularidad, id_version=7)
    assert t.columns[-1] == "pasos" and sorted(t["pasos"].unique()) == list(range(GRUPO[granularidad][0], GRUPO[granularidad][1] + 1))
    for _, g in t.groupby("pasos"):
        assert sorted(g["posicion_ranking"]) == list(range(1, len(g) + 1)) and g["fecha_objetivo"].nunique() == 1  # un ranking por paso


def test_la_tabla_de_un_paso_trae_pasos_igual_a_1() -> None:
    panel = pr.ampliar_panel(panel_sintetico("semana", colonias=30), "semana")
    variables = construir_variables(panel, "semana")
    ultimo = variables[variables["periodo"] == variables["periodo"].max()]
    assert (pr.tabla_predicciones(ultimo, ultimo["rezago_1"].astype(float), "semana", 1)["pasos"] == 1).all()


def test_el_identificador_de_un_grupo_cabe_en_20_caracteres_y_distingue_grupos() -> None:
    base = pr.identificador("a" * 64, "HGB", {"max_iter": 100}, "dia")
    ids = {pr.identificador("a" * 64, "HGB", {"max_iter": 100}, "dia", grupo) for grupo in config.GRUPOS_HORIZONTE["dia"][1:]}
    assert len(ids) == len(config.GRUPOS_HORIZONTE["dia"]) - 1 and base not in ids and all(len(i) <= 20 for i in ids)
    assert pr.identificador("a" * 64, "HGB", {"max_iter": 100}, "semana", (7, 10)) != pr.identificador("a" * 64, "HGB", {"max_iter": 100}, "semana", (4, 6))
    assert pr.identificador("a" * 64, "HGB", {"max_iter": 100}, "dia", (1, 1)) == base  # el grupo de un paso es la versión de siempre
    assert all(len(pr.identificador("a" * 64, "HGB", {}, g, grupo)) <= 20 for g in config.GRANULARIDADES for grupo in config.GRUPOS_HORIZONTE[g])


def test_el_grupo_de_un_paso_usa_los_mismos_archivos_de_siempre(tmp_path) -> None:
    assert modelos._sufijo((1, 1)) == "" and modelos._sufijo(None) == "" and modelos._sufijo((2, 7)) == "_2-7"
    modelos.guardar_oficial("dia", {"modelo": "HGB", "parametros": {}}, tmp_path, grupo=(1, 1))
    assert (tmp_path / "oficial_dia.json").exists()


def test_el_resumen_de_la_corrida_lista_las_versiones_de_todos_los_grupos() -> None:
    rs = [{"id_version_modelo": 7, "version": "dia-x", "nombre_algoritmo": "BASELINE_PROMEDIO", "creada": True, "filas": 10, "grupo": "1-1", "hash_dataset": "h"},
          {"id_version_modelo": 8, "version": "dia2-7-y", "nombre_algoritmo": "BASELINE_PROMEDIO", "creada": False, "filas": 20, "grupo": "2-7", "hash_dataset": "h"}]
    r = pr.resumen_corrida(rs)
    assert r["versiones"] == [7, 8] and [g["grupo"] for g in r["grupos"]] == ["1-1", "2-7"] and "hash_dataset" not in r["grupos"][0]


# ---------- la base: pasos en prediccion_riesgo ----------
def _tabla(id_version: int, colonias: list[int], pasos: int, fecha: str) -> pd.DataFrame:
    return pd.DataFrame({"id_version_modelo": id_version, "id_colonia": colonias, "fecha_objetivo": pd.Timestamp(fecha), "horizonte": "DIA",
                         "score_riesgo": [0, 50, 100][:len(colonias)], "puntaje": [0.1, 0.2, 0.3][:len(colonias)], "nivel_prioridad": ["BAJO", "MODERADO", "MUY_ALTO"][:len(colonias)],
                         "posicion_ranking": [3, 2, 1][:len(colonias)], "en_top_k": [False, False, True][:len(colonias)], "pasos": pasos})


def test_la_misma_fecha_puede_tener_predicciones_de_pasos_distintos(conexion) -> None:
    id_version, _ = pr.registrar_version(conexion, fila_de_version("dia-l8-1") | {"horizonte_min": 2, "horizonte_max": 7})
    colonias = [r[0] for r in conexion.execute(text("SELECT DISTINCT id_colonia FROM v_accidentes_activos WHERE id_colonia IS NOT NULL LIMIT 3"))]
    pr.guardar_predicciones(conexion, pd.concat([_tabla(id_version, colonias, 2, "2026-09-03"), _tabla(id_version, colonias, 3, "2026-09-03")]))
    pr.guardar_predicciones(conexion, _tabla(id_version, colonias, 2, "2026-09-03").assign(score_riesgo=100))  # repetir actualiza, no duplica
    cuenta = conexion.execute(text("SELECT count(*) FROM prediccion_riesgo WHERE id_version_modelo = :i"), {"i": id_version}).scalar()
    assert cuenta == 2 * len(colonias)
    assert sorted(r[0] for r in conexion.execute(text("SELECT DISTINCT pasos FROM prediccion_riesgo WHERE id_version_modelo = :i"), {"i": id_version})) == [2, 3]


def test_pasos_debe_ser_positivo(conexion) -> None:
    id_version, _ = pr.registrar_version(conexion, fila_de_version("dia-l8-2"))
    colonia = conexion.execute(text("SELECT id_colonia FROM v_accidentes_activos WHERE id_colonia IS NOT NULL LIMIT 1")).scalar()
    with pytest.raises(IntegrityError):
        pr.guardar_predicciones(conexion, _tabla(id_version, [colonia], 0, "2026-09-03"))


# ---------- de punta a punta por grupo (en una transacción que se deshace) ----------
@pytest.mark.parametrize("granularidad,nombre", [("dia", "MEDIA_MOVIL"), ("semana", "MEDIA_MOVIL_4")])
def test_ejecutar_un_grupo_registra_su_version_y_escribe_las_predicciones_de_cada_paso(conexion, tmp_path, granularidad: str, nombre: str) -> None:
    ids = [r[0] for r in conexion.execute(text("SELECT DISTINCT id_colonia FROM v_accidentes_activos WHERE id_colonia IS NOT NULL ORDER BY 1 LIMIT 30"))]
    panel = panel_sintetico(granularidad, ids, len(ids))
    a, b = GRUPO[granularidad]
    r1 = pr.ejecutar(conexion, panel, granularidad, {"modelo": nombre, "parametros": {}}, "2026-08-31", tmp_path, grupo=(a, b))
    version = pr.leer_version(conexion, r1["nombre_algoritmo"], r1["version"])
    assert r1["creada"] and r1["grupo"] == f"{a}-{b}" and (version["horizonte_min"], version["horizonte_max"]) == (a, b) and version["es_activa"] is False
    assert version["metricas_prueba"] is not None and len(version["version"]) <= 20
    filas = conexion.execute(text("SELECT pasos, count(*), min(fecha_objetivo), max(fecha_objetivo) FROM prediccion_riesgo WHERE id_version_modelo = :i GROUP BY pasos ORDER BY pasos"),
                             {"i": r1["id_version_modelo"]}).all()
    ultimo = panel["periodo"].max()
    assert [f[0] for f in filas] == list(range(a, b + 1)) and all(f[1] == len(ids) for f in filas)
    assert all(pd.Timestamp(f[2]) == pd.Timestamp(f[3]) == ultimo + f[0] * PASO[granularidad] for f in filas)  # un solo día por paso: C + h
    r2 = pr.ejecutar(conexion, panel, granularidad, {"modelo": nombre, "parametros": {}}, "2026-08-31", tmp_path, grupo=(a, b))
    assert not r2["creada"] and r2["id_version_modelo"] == r1["id_version_modelo"]
    assert conexion.execute(text("SELECT count(*) FROM prediccion_riesgo WHERE id_version_modelo = :i"), {"i": r1["id_version_modelo"]}).scalar() == len(ids) * (b - a + 1)


def test_ejecutar_el_grupo_de_un_paso_deja_pasos_igual_a_1(conexion, tmp_path) -> None:
    ids = [r[0] for r in conexion.execute(text("SELECT DISTINCT id_colonia FROM v_accidentes_activos WHERE id_colonia IS NOT NULL ORDER BY 1 LIMIT 30"))]
    r = pr.ejecutar(conexion, panel_sintetico("semana", ids, len(ids)), "semana", {"modelo": "MEDIA_MOVIL_4", "parametros": {}}, "2026-08-31", tmp_path)
    assert r["grupo"] == "1-1"
    assert conexion.execute(text("SELECT DISTINCT pasos FROM prediccion_riesgo WHERE id_version_modelo = :i"), {"i": r["id_version_modelo"]}).scalars().all() == [1]
    assert pr.leer_version(conexion, r["nombre_algoritmo"], r["version"])["horizonte_min"] is None  # las versiones de un paso no llevan grupo
