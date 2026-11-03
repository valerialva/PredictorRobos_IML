"""Baselines (docs/ml/protocolo_validacion.md): media móvil, promedio del mismo día de la semana y orden aleatorio."""
import numpy as np
import pandas as pd
import pytest

from pipeline import baseline as bl
from pipeline import config


def panel_conteos(robos: list[int], granularidad: str = "dia", colonia: int = 1, inicio: str = "2026-01-05") -> pd.DataFrame:
    paso = "D" if granularidad == "dia" else "7D"  # 2026-01-05 es lunes
    return pd.DataFrame({"id_colonia": colonia, "periodo": pd.date_range(inicio, periods=len(robos), freq=paso), "robos": robos})


# ---- media móvil (28 días / 4 semanas) ----
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_media_movil_es_la_media_de_los_periodos_previos_y_cero_sin_historia(granularidad: str) -> None:
    assert bl.media_movil(panel_conteos([2, 4, 6], granularidad), granularidad).tolist() == [0, 2, 3]


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_media_movil_usa_la_ventana_configurada_y_termina_en_el_periodo_anterior(granularidad: str) -> None:
    w = config.VENTANA_BASELINE[granularidad]
    b = bl.media_movil(panel_conteos([0] * w + [w, 0], granularidad), granularidad).tolist()
    assert b[w] == 0  # el periodo del conteo no se ve a sí mismo
    assert b[w + 1] == 1  # w robos entre w periodos previos


# ---- media móvil de 8 semanas (solo semana) ----
def test_media_movil_de_8_semanas_usa_8_periodos_y_termina_en_el_anterior() -> None:
    b = bl.media_movil(panel_conteos([0] * 8 + [8, 0], "semana"), "semana", ventana=8).tolist()
    assert b[8] == 0 and b[9] == 1  # el conteo de 8 se ve desde la semana siguiente, repartido entre 8 semanas
    cuatro = bl.media_movil(panel_conteos([0] * 8 + [8, 0], "semana"), "semana").tolist()
    assert cuatro[9] == 2  # la ventana de 4 semanas lo reparte entre 4


def test_agregar_baselines_en_semana_trae_4_semanas_8_semanas_y_azar() -> None:
    panel = panel_conteos([1] * 20, "semana")
    v = bl.agregar_baselines(panel.assign(etiqueta=0), panel, "semana")
    nuevas = {c for c in v.columns if c.startswith("baseline_")}
    assert nuevas == {"baseline_media_movil", "baseline_media_movil_8", "baseline_aleatorio"}  # sin el del mismo día de la semana


# ---- promedio del mismo día de la semana en las últimas 8 semanas (solo día) ----
def test_mismo_dia_de_la_semana_con_valores_calculados_a_mano() -> None:
    robos = [t % 9 for t in range(70)]
    b = bl.mismo_dia_semana(panel_conteos(robos), "dia").tolist()
    for t in (0, 5, 7, 30, 63, 69):
        previos = [robos[t - 7 * j] for j in range(1, 9) if t - 7 * j >= 0]  # D-7, D-14, ..., D-56
        assert b[t] == pytest.approx(sum(previos) / len(previos) if previos else 0.0), t


def test_mismo_dia_de_la_semana_no_aplica_a_semana() -> None:
    with pytest.raises(ValueError):
        bl.mismo_dia_semana(panel_conteos([1, 2, 3], "semana"), "semana")


# ---- orden aleatorio con semilla fija ----
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_aleatorio_es_reproducible_y_distinto_cada_periodo(granularidad: str) -> None:
    panel = pd.concat([panel_conteos([1] * 30, granularidad, c) for c in range(20)])
    a, b = bl.aleatorio(panel, granularidad), bl.aleatorio(panel, granularidad)
    pd.testing.assert_series_equal(a, b)
    por_periodo = a.groupby(level="periodo")
    assert (por_periodo.nunique() == 20).all()  # sin empates dentro de un periodo
    ordenes = {tuple(g.droplevel("periodo").sort_values().index) for _, g in por_periodo}
    assert len(ordenes) > 1  # el orden cambia de un periodo a otro


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_aleatorio_cambia_con_la_semilla(granularidad: str, monkeypatch: pytest.MonkeyPatch) -> None:
    panel = pd.concat([panel_conteos([1] * 5, granularidad, c) for c in range(20)])
    antes = bl.aleatorio(panel, granularidad)
    monkeypatch.setattr(config, "SEMILLA", config.SEMILLA + 1)
    assert not antes.equals(bl.aleatorio(panel, granularidad))


# ---- ningún baseline usa datos de D ni posteriores ----
FUNCIONES = [("media_movil", "dia", {}), ("media_movil", "semana", {}), ("media_movil", "semana", {"ventana": 8}),
            ("mismo_dia_semana", "dia", {}), ("aleatorio", "dia", {}), ("aleatorio", "semana", {})]


@pytest.mark.parametrize("nombre,granularidad,opciones", FUNCIONES)
def test_los_baselines_no_usan_datos_de_d_ni_posteriores(nombre: str, granularidad: str, opciones: dict) -> None:
    funcion = lambda panel, g: getattr(bl, nombre)(panel, g, **opciones)
    robos = [(7 * t + 3) % 5 for t in range(90)]
    d = 60
    base = pd.concat([panel_conteos(robos, granularidad, c) for c in (1, 2)])
    completo = funcion(base, granularidad)
    alterado = base.copy()
    alterado.loc[alterado["periodo"] >= base["periodo"].unique()[d], "robos"] += 17  # cambia D y todo lo posterior
    recortado = base[base["periodo"] < base["periodo"].unique()[d + 1]]  # se borra lo posterior a D
    hasta_d = completo.index.get_level_values("periodo") <= base["periodo"].unique()[d]
    for otro in (funcion(alterado, granularidad), funcion(recortado, granularidad)):
        pd.testing.assert_series_equal(completo[hasta_d], otro[otro.index.get_level_values("periodo") <= base["periodo"].unique()[d]])


# ---- columnas para evaluar ----
def test_agregar_baselines_une_por_colonia_y_periodo() -> None:
    panel = pd.concat([panel_conteos([5] * 40, "dia", 1), panel_conteos([0] * 40, "dia", 2)])
    v = bl.agregar_baselines(panel.assign(etiqueta=0), panel, "dia")
    assert {"baseline_media_movil", "baseline_mismo_dia", "baseline_aleatorio"} <= set(v.columns)
    assert v[v["id_colonia"] == 1]["baseline_media_movil"].tolist() == [0] + [5] * 39
    assert v[v["id_colonia"] == 2]["baseline_media_movil"].tolist() == [0] * 40
