"""Variables de cada colonia-periodo D con datos de periodos anteriores a D (docs/ml/variables.md)."""
import numpy as np
import pandas as pd
import pytest

from pipeline import config
from pipeline import variables as vr
from pipeline.baseline import puntuar_baseline

COLUMNAS = {
    "dia": ["dia_semana", "mes", "dia_mes", "rezago_1", "rezago_7", "rezago_14", "rezago_28", "suma_7", "suma_14"],
    "semana": ["semana_iso", "mes", "rezago_1", "rezago_2", "rezago_4", "suma_2", "suma_4"],
}
REZAGOS = {"dia": (1, 7, 14, 28), "semana": (1, 2, 4)}
VENTANAS = {"dia": (7, 14), "semana": (2, 4)}


def panel_conteos(robos: list[int], granularidad: str, colonia: int = 1, inicio: str = "2026-01-05") -> pd.DataFrame:
    paso = "D" if granularidad == "dia" else "7D"  # 2026-01-05 es lunes
    return pd.DataFrame({"id_colonia": colonia, "periodo": pd.date_range(inicio, periods=len(robos), freq=paso), "robos": robos})


def esperado(robos: list[int], granularidad: str) -> pd.DataFrame:
    """Rezagos y sumas calculados a mano: el periodo t solo mira los periodos t-1, t-2..."""
    n = len(robos)
    filas = {f"rezago_{k}": [robos[t - k] if t >= k else np.nan for t in range(n)] for k in REZAGOS[granularidad]}
    filas |= {f"suma_{w}": [sum(robos[t - w:t]) if t >= w else np.nan for t in range(n)] for w in VENTANAS[granularidad]}
    return pd.DataFrame(filas)


def solo_historia(v: pd.DataFrame, granularidad: str) -> list[str]:
    return [c for c in COLUMNAS[granularidad] if c.startswith(("rezago_", "suma_"))]


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_columnas_de_variables(granularidad: str) -> None:
    assert vr.columnas_variables(granularidad) == COLUMNAS[granularidad]
    v = vr.construir_variables(panel_conteos([1] * 45, granularidad), granularidad)
    assert list(v.columns) == ["id_colonia", "periodo", "robos", *COLUMNAS[granularidad]]


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_rezagos_y_sumas_con_valores_conocidos(granularidad: str) -> None:
    robos = [t % 4 + 1 for t in range(45)]
    v = vr.construir_variables(panel_conteos(robos, granularidad), granularidad)
    pd.testing.assert_frame_equal(v[solo_historia(v, granularidad)], esperado(robos, granularidad), check_dtype=False)


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_los_primeros_periodos_quedan_sin_valor_en_vez_de_cero(granularidad: str) -> None:
    v = vr.construir_variables(panel_conteos([5] * 45, granularidad), granularidad)
    for k in REZAGOS[granularidad]:
        assert v[f"rezago_{k}"].isna().sum() == k  # rezago k: no existe para los primeros k periodos
    for w in VENTANAS[granularidad]:
        assert v[f"suma_{w}"].isna().sum() == w  # la ventana de w periodos que termina en D-1 exige w periodos previos


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_cambiar_un_periodo_no_altera_sus_variables_ni_las_anteriores(granularidad: str) -> None:
    robos = [t % 4 + 1 for t in range(45)]
    alterados = robos.copy()
    alterados[30] += 50
    a = vr.construir_variables(panel_conteos(robos, granularidad), granularidad)
    b = vr.construir_variables(panel_conteos(alterados, granularidad), granularidad)
    historia = solo_historia(a, granularidad)
    pd.testing.assert_frame_equal(a.loc[:30, historia], b.loc[:30, historia])  # hasta el periodo alterado, incluido
    assert (a.loc[31, "rezago_1"] != b.loc[31, "rezago_1"])  # el siguiente sí lo ve


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_colonias_no_se_mezclan(granularidad: str) -> None:
    panel = pd.concat([panel_conteos([5] * 45, granularidad, 1), panel_conteos([0] * 45, granularidad, 2)])
    v = vr.construir_variables(panel, granularidad)
    for _, g in v.groupby("id_colonia"):
        assert np.isnan(g["rezago_1"].iloc[0])  # cada colonia empieza sin historia propia
    assert v[v["id_colonia"] == 2]["rezago_1"].dropna().eq(0).all()
    assert v[v["id_colonia"] == 1]["rezago_1"].dropna().eq(5).all()


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_solo_usa_el_conteo_total_no_la_etiqueta(granularidad: str) -> None:
    robos = [t % 4 + 1 for t in range(45)]
    sin = vr.construir_variables(panel_conteos(robos, granularidad), granularidad)
    con = vr.construir_variables(panel_conteos(robos, granularidad).assign(etiqueta=[t % 2 for t in range(45)]), granularidad)
    pd.testing.assert_frame_equal(sin[COLUMNAS[granularidad]], con[COLUMNAS[granularidad]])
    assert con["etiqueta"].tolist() == [t % 2 for t in range(45)]  # la etiqueta pasa tal cual, solo como objetivo


def test_calendario_diario() -> None:
    v = vr.construir_variables(panel_conteos([1, 1, 1], "dia", inicio="2026-01-30"), "dia")  # viernes 30 de enero
    assert v["dia_semana"].tolist() == [4, 5, 6]  # lunes = 0
    assert v["mes"].tolist() == [1, 1, 2]
    assert v["dia_mes"].tolist() == [30, 31, 1]


def test_calendario_semanal_usa_el_lunes_de_la_semana() -> None:
    v = vr.construir_variables(panel_conteos([1, 1, 1], "semana", inicio="2026-01-26"), "semana")  # lunes 26-ene, 2-feb, 9-feb
    assert v["semana_iso"].tolist() == [5, 6, 7]
    assert v["mes"].tolist() == [1, 2, 2]


@pytest.mark.parametrize("granularidad,sin_historia", [("dia", 28), ("semana", 4)])
def test_descartar_sin_historia_quita_los_primeros_periodos_de_cada_colonia(granularidad: str, sin_historia: int) -> None:
    panel = pd.concat([panel_conteos([1] * 45, granularidad, 1), panel_conteos([2] * 45, granularidad, 2)])
    v = vr.construir_variables(panel, granularidad)
    completas, descartadas = vr.descartar_sin_historia(v, granularidad)
    assert descartadas == 2 * sin_historia
    assert len(completas) == 2 * (45 - sin_historia)
    assert not completas[COLUMNAS[granularidad]].isna().any().any()
    assert completas.groupby("id_colonia")["periodo"].min().nunique() == 1  # ambas empiezan en el mismo periodo


# El baseline todavía lee la variable media_<ventana> de las variables anteriores; con esta especificación
# deja de existir y baseline.py debe calcular su propia media móvil (ver docs/ml/variables.md).
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_baseline_es_la_media_movil_de_su_ventana(granularidad: str) -> None:
    panel = panel_conteos([2, 4, 6], granularidad).assign(etiqueta=0)
    assert puntuar_baseline(vr.construir_variables(panel, granularidad), granularidad).tolist() == [0, 2, 3]
