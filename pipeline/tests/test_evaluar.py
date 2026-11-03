import numpy as np
import pandas as pd
import pytest

from pipeline import config
from pipeline.baseline import agregar_baseline
from pipeline.etiqueta import etiquetar
from pipeline.evaluar import candidato_baseline, evaluar, metricas, supera_baseline, ventanas_temporales
from pipeline.variables import columnas_variables, construir_variables


def panel_sintetico(granularidad: str, colonias: int = 30) -> pd.DataFrame:
    largo = config.PERIODOS_VENTANA[granularidad]
    paso = "D" if granularidad == "dia" else "7D"
    periodos = pd.date_range("2024-01-01", periods=config.N_VENTANAS * largo + 40, freq=paso)  # lunes
    rng = np.random.default_rng(0)
    malla = pd.MultiIndex.from_product([range(colonias), periodos], names=["id_colonia", "periodo"])
    ritmo = np.repeat(np.linspace(0.1, 2.0, colonias), len(periodos))  # colonias más o menos peligrosas
    return malla.to_frame(index=False).assign(robos=rng.poisson(ritmo))


def test_metricas_con_resultado_conocido() -> None:
    datos = pd.DataFrame({
        "periodo": pd.Timestamp("2026-01-05"), "puntaje": [5, 4, 3, 2, 1], "etiqueta": [1, 0, 1, 0, 0],
    })
    m = metricas(datos, k=2)  # top 2 = puntajes 5 y 4: 1 acierto de 2 positivos
    assert m["recall_at_k"] == 0.5 and m["precision_at_k"] == 0.5 and m["f1_score"] == 0.5
    assert 0 < m["pr_auc"] <= 1


def test_metricas_promedian_por_periodo_y_ignoran_periodos_sin_positivos_en_recall() -> None:
    a = pd.DataFrame({"periodo": pd.Timestamp("2026-01-05"), "puntaje": [3, 2, 1], "etiqueta": [1, 0, 0]})
    b = pd.DataFrame({"periodo": pd.Timestamp("2026-01-06"), "puntaje": [3, 2, 1], "etiqueta": [0, 0, 0]})
    m = metricas(pd.concat([a, b]), k=1)
    assert m["recall_at_k"] == 1.0  # el periodo sin positivos no cuenta
    assert m["precision_at_k"] == 0.5  # sí cuenta en precision: 1 acierto de 1 y 0 de 1


def test_empates_toman_exactamente_k_y_son_reproducibles() -> None:
    datos = pd.DataFrame({"periodo": pd.Timestamp("2026-01-05"), "puntaje": 0.0, "etiqueta": [1] * 5 + [0] * 5})
    assert metricas(datos, k=3)["precision_at_k"] in {0, 1 / 3, 2 / 3, 1}
    assert metricas(datos, k=3) == metricas(datos, k=3)


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_ventanas_consecutivas_sin_traslape_y_terminan_al_final(granularidad: str) -> None:
    largo = config.PERIODOS_VENTANA[granularidad]
    periodos = panel_sintetico(granularidad)["periodo"]
    ventanas = ventanas_temporales(periodos, granularidad)
    assert len(ventanas) == config.N_VENTANAS
    assert ventanas[-1][1] == periodos.max()
    paso = pd.to_timedelta(1 if granularidad == "dia" else 7, unit="D")
    for (_, fin), (inicio, _) in zip(ventanas, ventanas[1:]):
        assert inicio == fin + paso
    assert (ventanas[0][1] - ventanas[0][0]) / paso == largo - 1


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_serie_muy_corta_falla(granularidad: str) -> None:
    with pytest.raises(ValueError):
        ventanas_temporales(pd.Series(pd.date_range("2026-01-05", periods=5)), granularidad)


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_evaluar_oraculo_supera_al_baseline_y_el_entrenamiento_es_anterior(granularidad: str) -> None:
    panel = etiquetar(panel_sintetico(granularidad), granularidad)
    variables = agregar_baseline(construir_variables(panel, granularidad), panel, granularidad)
    inicios = {}

    def oraculo(entrenamiento: pd.DataFrame, prueba: pd.DataFrame) -> pd.Series:
        inicios[prueba["periodo"].min()] = entrenamiento["periodo"].max() < prueba["periodo"].min()
        return prueba["etiqueta"].astype(float)

    res = evaluar(variables, granularidad, {"BASELINE_PROMEDIO": candidato_baseline, "ORACULO": oraculo}, k=5)
    assert len(res) == 2 * config.N_VENTANAS
    assert all(inicios.values())
    assert supera_baseline(res, "ORACULO")
    assert not supera_baseline(res, "BASELINE_PROMEDIO", baseline="ORACULO")


def test_supera_baseline_exige_dos_ventanas_y_el_promedio() -> None:
    def resultados(modelo: list[float]) -> pd.DataFrame:
        return pd.DataFrame({"modelo": ["BASELINE_PROMEDIO"] * 3 + ["M"] * 3, "ventana": [1, 2, 3] * 2,
                             "recall_at_k": [0.3, 0.3, 0.3] + modelo})
    assert supera_baseline(resultados([0.5, 0.4, 0.1]), "M")  # gana 2 de 3 y el promedio
    assert not supera_baseline(resultados([0.4, 0.2, 0.2]), "M")  # gana solo 1
    assert not supera_baseline(resultados([0.31, 0.31, 0.0]), "M")  # gana 2 pero pierde el promedio


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_el_entrenamiento_excluye_las_filas_sin_historia(granularidad: str) -> None:
    panel = etiquetar(panel_sintetico(granularidad), granularidad)
    variables = agregar_baseline(construir_variables(panel, granularidad), panel, granularidad)  # con NaN al inicio
    assert variables[columnas_variables(granularidad)].isna().any().any()
    vistos = []

    def espia(entrenamiento: pd.DataFrame, prueba: pd.DataFrame) -> pd.Series:
        vistos.append(entrenamiento)
        return prueba["etiqueta"].astype(float)

    evaluar(variables, granularidad, {"ESPIA": espia}, k=5)
    assert vistos and all(not e[columnas_variables(granularidad)].isna().any().any() for e in vistos)
