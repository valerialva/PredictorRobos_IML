"""SC-008 L2: corte dinámico de la prueba (D23) y universo de colonias fijado con los datos de cada entrenamiento (R18, D24)."""
import numpy as np
import pandas as pd
import pytest

from pipeline import baseline as bl
from pipeline import config
from pipeline import evaluar as ev
from pipeline.etiqueta import etiquetar
from pipeline.variables import construir_variables, descartar_sin_historia

CORTE = {"dia": "2026-09-30", "semana": "2026-09-28"}  # semana: lunes de la última semana


def periodos(granularidad: str, hasta: str) -> pd.Series:
    if granularidad == "dia":
        return pd.Series(pd.date_range("2020-01-01", hasta, freq="D"))
    return pd.Series(pd.date_range("2020-01-06", hasta, freq="7D"))


# ---------- protocolo con corte dinámico ----------
def test_el_protocolo_con_el_corte_de_hoy_es_el_de_siempre() -> None:
    p = config.protocolo("2026-08-31")
    assert p == {"entrenamiento": ("2020-01-01", "2024-12-31"), "validacion": ("2025-01-01", "2025-12-31"), "prueba": ("2026-01-01", "2026-08-31")}


def test_un_corte_nuevo_solo_mueve_el_final_de_la_prueba() -> None:
    p = config.protocolo("2026-09-30")
    assert p["prueba"] == ("2026-01-01", "2026-09-30")
    assert p["entrenamiento"] == config.ENTRENAMIENTO and p["validacion"] == config.VALIDACION  # D21 y su validación quedan intactas


def test_un_corte_dentro_de_la_validacion_falla() -> None:
    with pytest.raises(ValueError):
        config.protocolo("2025-12-31")


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_septiembre_entra_a_la_prueba_y_nada_se_descarta(granularidad: str) -> None:
    p = periodos(granularidad, CORTE[granularidad])
    etiquetas = ev.particion(p, granularidad)
    assert "descartado" not in set(etiquetas)
    assert (etiquetas[p >= pd.Timestamp("2026-09-01")] == "prueba").all()


# ---------- universo de colonias (R18) ----------
def panel_con_colonias_nuevas(granularidad: str) -> pd.DataFrame:
    """Colonias 1 a 3 con historia completa; la 98 tiene su primer robo en 2025 y la 99 en 2026."""
    p = periodos(granularidad, CORTE[granularidad])
    rng = np.random.default_rng(0)
    malla = pd.MultiIndex.from_product([[1, 2, 3, 98, 99], p], names=["id_colonia", "periodo"]).to_frame(index=False)
    robos = rng.poisson(0.8, len(malla))
    robos[(malla["id_colonia"] == 98) & (malla["periodo"] < pd.Timestamp("2025-06-01"))] = 0
    robos[(malla["id_colonia"] == 99) & (malla["periodo"] < pd.Timestamp("2026-02-01"))] = 0
    return malla.assign(robos=robos)


def preparar(granularidad: str) -> pd.DataFrame:
    panel = etiquetar(panel_con_colonias_nuevas(granularidad), granularidad)
    variables = bl.agregar_baselines(construir_variables(panel, granularidad), panel, granularidad)
    return descartar_sin_historia(variables, granularidad)[0]


def test_colonias_conocidas_hasta_una_fecha() -> None:
    panel = panel_con_colonias_nuevas("dia")
    assert ev.colonias_conocidas(panel, "2024-12-31") == {1, 2, 3}
    assert ev.colonias_conocidas(panel, "2025-12-31") == {1, 2, 3, 98}
    assert ev.colonias_conocidas(panel, "2026-09-30") == {1, 2, 3, 98, 99}


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_la_validacion_solo_ve_las_colonias_con_robos_hasta_el_fin_del_entrenamiento(granularidad: str) -> None:
    vistos: list[tuple[set, set]] = []

    def espia(entrenamiento: pd.DataFrame, evaluado: pd.DataFrame) -> pd.Series:
        vistos.append((set(entrenamiento["id_colonia"]), set(evaluado["id_colonia"])))
        return evaluado["baseline_media_movil"]

    ev.evaluar(preparar(granularidad), granularidad, {"ESPIA": espia})
    entrenamiento, evaluado = vistos[0]
    assert evaluado == {1, 2, 3} and entrenamiento == {1, 2, 3}  # ni la 98 (primer robo en 2025) ni la 99 (2026)


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_la_prueba_ve_las_colonias_conocidas_hasta_el_fin_de_la_validacion(granularidad: str) -> None:
    vistos: list[set] = []

    def espia(entrenamiento: pd.DataFrame, evaluado: pd.DataFrame) -> pd.Series:
        vistos.append(set(evaluado["id_colonia"]))
        return evaluado["baseline_media_movil"]

    variables = preparar(granularidad)
    ev.evaluar_prueba(variables, granularidad, {"ESPIA": espia}, {"ESPIA": 0.5}, confirmado=True)
    assert vistos[0] == {1, 2, 3, 98}  # la 99 aparece en 2026: no entra al ranking


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_el_universo_no_cambia_si_se_agregan_registros_despues_del_fin_del_entrenamiento(granularidad: str) -> None:
    a = panel_con_colonias_nuevas(granularidad)
    b = a.copy()
    b.loc[(b["id_colonia"] == 99) & (b["periodo"] == pd.Timestamp("2025-03-05" if granularidad == "dia" else "2025-03-03")), "robos"] = 4
    assert ev.colonias_conocidas(a, config.ENTRENAMIENTO[1]) == ev.colonias_conocidas(b, config.ENTRENAMIENTO[1]) == {1, 2, 3}
