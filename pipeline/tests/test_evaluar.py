"""Protocolo de validación (docs/ml/protocolo_validacion.md): periodos, métricas por periodo y evaluación sin tocar la prueba."""
import numpy as np
import pandas as pd
import pytest

from pipeline import baseline as bl
from pipeline import config
from pipeline import evaluar as ev
from pipeline.etiqueta import etiquetar
from pipeline.variables import construir_variables, descartar_sin_historia


# ---------- particiones en el tiempo ----------
def periodos(granularidad: str) -> pd.Series:
    if granularidad == "dia":
        return pd.Series(pd.date_range("2020-01-01", "2026-08-31", freq="D"))
    return pd.Series(pd.date_range("2020-01-06", "2026-08-24", freq="7D"))  # lunes


@pytest.mark.parametrize("granularidad,esperado", [("dia", (1827, 365, 243, 0)), ("semana", (261, 52, 34, 0))])
def test_particion_cuenta_los_periodos_de_cada_conjunto(granularidad: str, esperado: tuple[int, ...]) -> None:
    etiquetas = ev.particion(periodos(granularidad), granularidad)
    cuenta = etiquetas.value_counts()
    assert tuple(cuenta.get(c, 0) for c in ("entrenamiento", "validacion", "prueba", "descartado")) == esperado


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_los_conjuntos_no_se_traslapan_y_van_en_orden(granularidad: str) -> None:
    p = periodos(granularidad)  # con semana, cada periodo es el lunes de su semana
    etiquetas = ev.particion(p, granularidad)
    assert set(etiquetas) == {"entrenamiento", "validacion", "prueba"}  # cada periodo en exactamente un conjunto
    rangos = {c: (p[etiquetas == c].min(), p[etiquetas == c].max()) for c in ("entrenamiento", "validacion", "prueba")}
    assert rangos["entrenamiento"][1] < rangos["validacion"][0]
    assert rangos["validacion"][1] < rangos["prueba"][0]
    assert rangos["entrenamiento"][0] >= pd.Timestamp("2020-01-01") and rangos["entrenamiento"][1] <= pd.Timestamp("2024-12-31")
    assert rangos["validacion"][0] >= pd.Timestamp("2025-01-01") and rangos["validacion"][1] <= pd.Timestamp("2025-12-31")
    assert rangos["prueba"][0] >= pd.Timestamp("2026-01-01") and rangos["prueba"][1] <= pd.Timestamp("2026-08-31")


def test_una_semana_pertenece_al_periodo_en_que_cae_su_lunes() -> None:
    p = periodos("semana")
    etiquetas = ev.particion(p, "semana")
    esperado = {"2024-12-23": "entrenamiento", "2024-12-30": "entrenamiento",  # su domingo ya es de 2025, pero el lunes es de 2024
                "2025-01-06": "validacion", "2025-12-29": "validacion",  # su domingo ya es de 2026, pero el lunes es de 2025
                "2026-01-05": "prueba", "2026-08-24": "prueba"}
    for lunes, conjunto in esperado.items():
        assert etiquetas[p == pd.Timestamp(lunes)].iloc[0] == conjunto, lunes


# ---------- métricas por periodo ----------
def un_dia(fecha: str, positivos: list[int], n: int = 10) -> pd.DataFrame:
    """n colonias con puntaje n..1 (la colonia 0 es la de mayor puntaje); las colonias de `positivos` tienen etiqueta 1."""
    return pd.DataFrame({"periodo": pd.Timestamp(fecha), "id_colonia": range(n), "puntaje": np.arange(n, 0, -1, dtype=float),
                         "etiqueta": [int(c in positivos) for c in range(n)]})


def test_un_dia_con_3_positivos_y_k_igual_2() -> None:
    m = ev.metricas_por_periodo(un_dia("2026-01-05", [0, 1, 5]), ks=(2,))
    assert m.loc[pd.Timestamp("2026-01-05"), "recall_at_2"] == pytest.approx(2 / 3)  # el top 2 acierta 2 de los 3 positivos
    assert m.loc[pd.Timestamp("2026-01-05"), "precision_at_2"] == pytest.approx(1.0)
    assert m.loc[pd.Timestamp("2026-01-05"), "n_positivos"] == 3


def test_metricas_con_varios_k() -> None:
    m = ev.metricas_por_periodo(un_dia("2026-01-05", [0, 1, 5]), ks=(2, 3, 10)).iloc[0]
    assert (m["recall_at_3"], m["precision_at_3"]) == (pytest.approx(2 / 3), pytest.approx(2 / 3))  # top 3: colonias 0, 1, 2
    assert (m["recall_at_10"], m["precision_at_10"]) == (pytest.approx(1.0), pytest.approx(3 / 10))


def test_resumen_promedia_por_dia_y_excluye_los_dias_sin_positivos() -> None:
    datos = pd.concat([un_dia("2026-01-05", [0, 1, 5]), un_dia("2026-01-06", [0, 4, 5]), un_dia("2026-01-07", [])])
    por_periodo = ev.metricas_por_periodo(datos, ks=(2,))
    resumen = ev.resumir(por_periodo)
    assert resumen["recall_at_2"] == pytest.approx((2 / 3 + 1 / 3) / 2)
    assert resumen["precision_at_2"] == pytest.approx((1.0 + 0.5) / 2)
    assert resumen["periodos_evaluados"] == 2 and resumen["periodos_excluidos_sin_positivos"] == 1


def test_resumen_por_mes() -> None:
    datos = pd.concat([un_dia("2026-01-05", [0, 1, 5]), un_dia("2026-01-06", [0, 4, 5]), un_dia("2026-02-02", [0, 1])])
    por_mes = ev.resumir_por_mes(ev.metricas_por_periodo(datos, ks=(2,)))
    assert por_mes.index.tolist() == ["2026-01", "2026-02"]
    assert por_mes.loc["2026-01", "recall_at_2"] == pytest.approx(0.5) and por_mes.loc["2026-02", "recall_at_2"] == pytest.approx(1.0)
    assert por_mes["periodos_evaluados"].tolist() == [2, 1]


# ---------- F1 con umbral elegido en validación y PR-AUC global ----------
DATOS_UMBRAL = pd.DataFrame({"periodo": pd.Timestamp("2025-03-01"), "id_colonia": range(5),
                             "puntaje": [0.9, 0.8, 0.7, 0.2, 0.1], "etiqueta": [1, 1, 0, 1, 0]})


def test_el_umbral_es_el_que_maximiza_el_f1_y_se_aplica_tal_cual_a_otros_datos() -> None:
    umbral = ev.elegir_umbral(DATOS_UMBRAL)
    assert umbral == pytest.approx(0.2)  # TP=3, FP=1, FN=0: F1 = 6/7, el mejor de los cinco cortes posibles
    assert ev.f1_con_umbral(DATOS_UMBRAL, umbral) == pytest.approx(6 / 7)
    # Con otros datos, el mismo umbral 0.2 predice positivas las colonias de puntaje >= 0.2 (4 de 5).
    otros = DATOS_UMBRAL.assign(puntaje=[0.5, 0.4, 0.3, 0.2, 0.1], etiqueta=[0, 1, 0, 0, 1])
    assert ev.f1_con_umbral(otros, umbral) == pytest.approx(1 / 3)  # TP=1, FP=3, FN=1: P=0.25, R=0.5, F1=2*0.25*0.5/0.75


def test_pr_auc_global_con_valor_conocido() -> None:
    assert ev.pr_auc(DATOS_UMBRAL) == pytest.approx(1 / 3 + 1 / 3 + 0.75 / 3)  # precisión en cada positivo recuperado


# ---------- evaluar no toca la prueba ----------
def panel_sintetico(granularidad: str, colonias: int = 60) -> pd.DataFrame:
    p = periodos(granularidad)
    rng = np.random.default_rng(0)
    malla = pd.MultiIndex.from_product([range(colonias), p], names=["id_colonia", "periodo"]).to_frame(index=False)
    return malla.assign(robos=rng.poisson(np.repeat(np.linspace(0.05, 1.5, colonias), len(p))))


def preparar(granularidad: str) -> pd.DataFrame:
    panel = etiquetar(panel_sintetico(granularidad), granularidad)
    variables = bl.agregar_baselines(construir_variables(panel, granularidad), panel, granularidad)
    return descartar_sin_historia(variables, granularidad)[0]


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_evaluar_nunca_entrega_filas_de_la_prueba_ni_traslapa_los_conjuntos(granularidad: str) -> None:
    vistos: dict[str, list[pd.DataFrame]] = {"entrenamiento": [], "prueba": []}

    def espia(entrenamiento: pd.DataFrame, evaluado: pd.DataFrame) -> pd.Series:
        vistos["entrenamiento"].append(entrenamiento)
        vistos["prueba"].append(evaluado)
        return evaluado["baseline_media_movil"]

    ev.evaluar(preparar(granularidad), granularidad, {"ESPIA": espia})
    entrenamiento, evaluado = vistos["entrenamiento"][0], vistos["prueba"][0]
    assert entrenamiento["periodo"].max() < pd.Timestamp("2025-01-01") and evaluado["periodo"].between("2025-01-01", "2025-12-31").all()
    assert not (evaluado["periodo"] >= pd.Timestamp("2026-01-01")).any()  # ninguna fila de 2026 llega a un candidato
    assert not entrenamiento["periodo"].isin(evaluado["periodo"]).any()


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_evaluar_se_niega_a_usar_el_periodo_de_prueba(granularidad: str) -> None:
    with pytest.raises(ValueError, match="prueba"):
        ev.evaluar(preparar(granularidad), granularidad, {}, conjunto="prueba")


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_evaluar_reporta_resumen_por_mes_umbral_f1_y_pr_auc_por_candidato(granularidad: str) -> None:
    candidatos = {"MEDIA_MOVIL": lambda e, p: p["baseline_media_movil"], "ALEATORIO": lambda e, p: p["baseline_aleatorio"]}
    resultado = ev.evaluar(preparar(granularidad), granularidad, candidatos)
    assert set(resultado) == {"MEDIA_MOVIL", "ALEATORIO"}
    r = resultado["MEDIA_MOVIL"]
    assert {"recall_at_10", "recall_at_20", "recall_at_50", "precision_at_10", "precision_at_20", "precision_at_50"} <= set(r["resumen"])
    assert r["por_mes"].index.tolist()[0] == "2025-01" and len(r["por_mes"]) == 12
    assert 0 <= r["f1"] <= 1 and 0 <= r["pr_auc"] <= 1 and r["umbral"] is not None
    assert len(r["por_periodo"]) == (365 if granularidad == "dia" else 52)  # cada día o cada semana (lunes) de 2025
    assert r["por_trimestre"].index.tolist() == ["2025-T1", "2025-T2", "2025-T3", "2025-T4"]


# ---------- empates: E para medir (valor esperado), A para mostrar (azar con semilla) ----------
PUNTAJES_EMPATADOS = [3, 3, 3, 3, 2, 2, 1, 1, 1, 1]  # tres grupos de empate de 4, 2 y 4 colonias


def con_empates(positivos: list[int], fecha: str = "2026-01-05") -> pd.DataFrame:
    return pd.DataFrame({"periodo": pd.Timestamp(fecha), "id_colonia": range(10), "puntaje": [float(p) for p in PUNTAJES_EMPATADOS],
                         "etiqueta": [int(c in positivos) for c in range(10)]})


@pytest.mark.parametrize("k,aciertos", [(2, 0.5), (5, 1.0), (6, 1.0), (7, 1.25)])
def test_el_valor_esperado_reparte_los_lugares_del_corte_entre_los_empatados(k: int, aciertos: float) -> None:
    # Positivos: la colonia 0 (grupo de puntaje 3, de 4) y la colonia 6 (grupo de puntaje 1, de 4).
    # K=2: 2 lugares en un grupo de 4 con 1 positivo -> 2*1/4 = 0.5 aciertos esperados.
    # K=5: el grupo de 4 entra completo (1 acierto) y queda 1 lugar en el grupo de 2 sin positivos -> 1.0.
    # K=7: grupo de 4 (1) + grupo de 2 (0) + 1 lugar en el último grupo de 4 con 1 positivo -> 1 + 1/4.
    m = ev.metricas_por_periodo(con_empates([0, 6]), ks=(k,)).iloc[0]
    assert m[f"precision_at_{k}"] == pytest.approx(aciertos / k)
    assert m[f"recall_at_{k}"] == pytest.approx(aciertos / 2)


def test_las_metricas_no_dependen_del_orden_de_las_filas_ni_de_la_semilla(monkeypatch: pytest.MonkeyPatch) -> None:
    datos = con_empates([0, 6])
    base = ev.metricas_por_periodo(datos, ks=(2, 7))
    barajado = datos.sample(frac=1, random_state=3)
    monkeypatch.setattr(config, "SEMILLA", config.SEMILLA + 5)
    pd.testing.assert_frame_equal(base, ev.metricas_por_periodo(barajado, ks=(2, 7)))


def test_el_valor_esperado_coincide_con_el_promedio_de_muchos_desempates_al_azar() -> None:
    datos = con_empates([0, 6])
    rng = np.random.default_rng(1)
    simulados = []
    for _ in range(4000):
        orden = np.lexsort((rng.random(10), -datos["puntaje"].to_numpy()))  # puntaje descendente, empates al azar
        simulados.append(datos["etiqueta"].to_numpy()[orden][:7].sum())
    esperado = ev.metricas_por_periodo(datos, ks=(7,)).iloc[0]["precision_at_7"] * 7
    assert np.mean(simulados) == pytest.approx(esperado, abs=0.05)


def test_ranking_para_mostrar_desempata_al_azar_con_semilla_fija(monkeypatch: pytest.MonkeyPatch) -> None:
    datos = pd.concat([con_empates([0, 6], "2026-01-05"), con_empates([0, 6], "2026-01-06")])
    r = ev.ranking(datos, "dia")
    for _, g in r.groupby("periodo"):
        assert g["puntaje"].is_monotonic_decreasing and g["posicion"].tolist() == list(range(1, 11))
    pd.testing.assert_frame_equal(r, ev.ranking(datos.sample(frac=1, random_state=7), "dia"))  # no depende del orden de entrada
    primeros = {tuple(g["id_colonia"].iloc[:4]) for _, g in r.groupby("periodo")}
    assert all(set(p) == {0, 1, 2, 3} for p in primeros)  # los 4 del puntaje 3 van primero, en algún orden
    monkeypatch.setattr(config, "SEMILLA", config.SEMILLA + 1)
    assert not r["id_colonia"].equals(ev.ranking(datos, "dia")["id_colonia"])


# ---------- trimestres, desempate en semana y baselines que se evalúan ----------
def test_resumen_por_trimestre() -> None:
    datos = pd.concat([un_dia("2026-01-05", [0, 1, 5]), un_dia("2026-03-30", [0, 4, 5]), un_dia("2026-04-06", [0, 1])])
    t = ev.resumir_por_trimestre(ev.metricas_por_periodo(datos, ks=(2,)))
    assert t.index.tolist() == ["2026-T1", "2026-T2"]
    assert t.loc["2026-T1", "recall_at_2"] == pytest.approx((2 / 3 + 1 / 3) / 2) and t.loc["2026-T2", "recall_at_2"] == pytest.approx(1.0)
    assert t["periodos_evaluados"].tolist() == [2, 1]


def test_el_trimestre_de_una_semana_es_el_de_su_lunes() -> None:
    datos = pd.concat([un_dia("2026-03-30", [0, 1]), un_dia("2026-04-06", [0, 1])])  # la semana del 30-mar cruza a abril
    t = ev.resumir_por_trimestre(ev.metricas_por_periodo(datos, ks=(2,)))
    assert t["periodos_evaluados"].to_dict() == {"2026-T1": 1, "2026-T2": 1}


def test_el_ranking_semanal_desempata_igual_que_el_diario() -> None:
    datos = pd.concat([con_empates([0, 6], "2026-01-05"), con_empates([0, 6], "2026-01-12")])  # dos lunes
    r = ev.ranking(datos, "semana")
    for _, g in r.groupby("periodo"):
        assert g["puntaje"].is_monotonic_decreasing and g["posicion"].tolist() == list(range(1, 11))
    pd.testing.assert_frame_equal(r, ev.ranking(datos.sample(frac=1, random_state=4), "semana"))
    assert ev.ranking(datos, "semana")["id_colonia"].tolist() == ev.ranking(datos, "dia")["id_colonia"].tolist()  # mismo azar con semilla fija


def test_baselines_que_se_evaluan_por_granularidad() -> None:
    assert set(ev.candidatos_baseline("dia")) == {"MEDIA_MOVIL", "MISMO_DIA_SEMANA", "ALEATORIO"}
    assert set(ev.candidatos_baseline("semana")) == {"MEDIA_MOVIL_4", "MEDIA_MOVIL_8", "ALEATORIO"}


# ---------- regla de selección de modelos (D21) ----------
MESES = [f"2025-{m:02d}" for m in range(1, 13)]


def resultado_mensual(por_k: dict[int, list[float]]) -> dict:
    """Resultado de `evaluar` con el Recall@K de cada mes; el resumen es el promedio de los 12 meses."""
    por_mes = pd.DataFrame({f"recall_at_{k}": v for k, v in por_k.items()}, index=pd.Index(MESES, name="mes"))
    return {"por_mes": por_mes, "resumen": {f"recall_at_{k}": float(np.mean(v)) for k, v in por_k.items()}}


def plano(valor: float) -> dict:
    return resultado_mensual({k: [valor] * 12 for k in (10, 20, 50)})


def candidato_con(valores: list[float]) -> dict:
    return resultado_mensual({k: valores for k in (10, 20, 50)})


def test_pasa_con_promedio_mayor_y_8_meses_ganados() -> None:
    resultados = {"BASE_A": plano(0.10), "BASE_B": plano(0.12), "MODELO": candidato_con([0.13] * 8 + [0.11] * 4)}
    r = ev.cumple_regla(resultados, "MODELO", baselines=("BASE_A", "BASE_B"))
    assert r["cumple"] and r["mejor_baseline"] == "BASE_B" and r["meses_ganados"] == 8 and r["meses"] == 12
    assert r["promedio_candidato"] == pytest.approx((8 * 0.13 + 4 * 0.11) / 12) and r["promedio_baseline"] == pytest.approx(0.12)


def test_no_pasa_con_solo_7_meses_aunque_el_promedio_sea_mayor() -> None:
    r = ev.cumple_regla({"BASE": plano(0.12), "MODELO": candidato_con([0.15] * 7 + [0.11] * 5)}, "MODELO", baselines=("BASE",))
    assert r["meses_ganados"] == 7 and r["promedio_candidato"] > r["promedio_baseline"] and not r["cumple"]


def test_no_pasa_con_10_meses_si_el_promedio_no_mejora() -> None:
    r = ev.cumple_regla({"BASE": plano(0.12), "MODELO": candidato_con([0.121] * 10 + [0.05] * 2)}, "MODELO", baselines=("BASE",))
    assert r["meses_ganados"] == 10 and r["promedio_candidato"] < r["promedio_baseline"] and not r["cumple"]


def test_un_empate_no_cuenta_como_mes_ganado() -> None:
    r = ev.cumple_regla({"BASE": plano(0.12), "MODELO": candidato_con([0.12] * 6 + [0.2] * 6)}, "MODELO", baselines=("BASE",))
    assert r["meses_ganados"] == 6 and not r["cumple"]


def test_el_promedio_es_el_de_los_tres_k_y_el_aleatorio_nunca_es_el_mejor_baseline() -> None:
    modelo = resultado_mensual({10: [0.05] * 12, 20: [0.10] * 12, 50: [0.30] * 12})
    assert ev.promedio_recall(modelo) == pytest.approx(0.15)
    resultados = {"BASE": plano(0.14), "ALEATORIO": plano(0.9), "MODELO": modelo}
    r = ev.cumple_regla(resultados, "MODELO", baselines=("BASE", "ALEATORIO"))
    assert r["mejor_baseline"] == "BASE" and r["cumple"]  # ALEATORIO se ignora aunque tenga el promedio más alto
