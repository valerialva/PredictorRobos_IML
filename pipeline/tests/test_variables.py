import pandas as pd
import pytest

from pipeline import config
from pipeline.baseline import puntuar_baseline
from pipeline.variables import columnas_variables, construir_variables


def panel_de(robos: list[int], etiquetas: list[int], granularidad: str, colonia: int = 1) -> pd.DataFrame:
    paso = "D" if granularidad == "dia" else "7D"
    periodos = pd.date_range("2026-01-05", periods=len(robos), freq=paso)  # 2026-01-05 es lunes
    return pd.DataFrame({"id_colonia": colonia, "periodo": periodos, "robos": robos, "etiqueta": etiquetas})


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_variables_son_del_pasado(granularidad: str) -> None:
    v = construir_variables(panel_de([1, 2, 3, 4], [0, 1, 0, 1], granularidad), granularidad)
    assert v["robos_ult1"].tolist() == [0, 1, 2, 3]
    assert v["top_ult1"].tolist() == [0, 0, 1, 0]
    assert v["media_historica"].tolist() == [0, 1, 1.5, 2]
    ventana_corta = f"media_{config.VENTANAS[granularidad][0]}"
    assert v[ventana_corta].tolist() == [0, 1, 1.5, 2]  # la ventana aún no se llena: promedia lo que hay


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_cambiar_un_periodo_no_altera_sus_variables_ni_las_anteriores(granularidad: str) -> None:
    base = panel_de([1, 2, 3, 4, 5], [0, 1, 0, 1, 1], granularidad)
    alterado = base.copy()
    alterado.loc[3, ["robos", "etiqueta"]] = [99, 0]
    a, b = construir_variables(base, granularidad), construir_variables(alterado, granularidad)
    columnas = [c for c in columnas_variables(granularidad) if c not in ("dia_semana", "semana_iso", "mes")]
    pd.testing.assert_frame_equal(a.loc[:3, columnas], b.loc[:3, columnas])  # hasta el periodo alterado
    assert not a.loc[4, columnas].equals(b.loc[4, columnas])  # el siguiente sí lo ve


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_colonias_no_se_mezclan(granularidad: str) -> None:
    panel = pd.concat([panel_de([5, 5, 5], [1, 1, 1], granularidad, 1), panel_de([0, 0, 0], [0, 0, 0], granularidad, 2)])
    v = construir_variables(panel, granularidad)
    assert v[v["id_colonia"] == 2]["robos_ult1"].tolist() == [0, 0, 0]
    assert v[v["id_colonia"] == 1]["robos_ult1"].tolist() == [0, 5, 5]


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_columnas_y_calendario(granularidad: str) -> None:
    v = construir_variables(panel_de([1, 2, 3], [0, 0, 0], granularidad), granularidad)
    assert set(columnas_variables(granularidad)) <= set(v.columns)
    assert v["mes"].eq(1).all()
    if granularidad == "dia":
        assert v["dia_semana"].tolist() == [0, 1, 2]  # lunes, martes, miércoles
    else:
        assert v["semana_iso"].tolist() == [2, 3, 4]


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_baseline_es_la_media_movil_de_su_ventana(granularidad: str) -> None:
    v = construir_variables(panel_de([2, 4, 6], [0, 0, 0], granularidad), granularidad)
    assert puntuar_baseline(v, granularidad).tolist() == [0, 2, 3]
