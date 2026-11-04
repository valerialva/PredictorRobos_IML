"""Variables de cada colonia-periodo D con datos de periodos anteriores a D (docs/ml/variables.md)."""
import numpy as np
import pandas as pd
import pytest

from pipeline import config
from pipeline import variables as vr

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


# ---- Semana: sin fuga y caso calculado a mano ----
SEMANAS = [3, 0, 5, 2, 7, 1, 4, 6]  # robos de una colonia en 8 semanas consecutivas
NAN = np.nan


def test_semana_rezagos_y_sumas_calculados_a_mano() -> None:
    v = vr.construir_variables(panel_conteos(SEMANAS, "semana"), "semana")
    assert v["rezago_1"].tolist() == pytest.approx([NAN, 3, 0, 5, 2, 7, 1, 4], nan_ok=True)
    assert v["rezago_2"].tolist() == pytest.approx([NAN, NAN, 3, 0, 5, 2, 7, 1], nan_ok=True)  # semana 2 -> robos de la semana 0
    assert v["rezago_4"].tolist() == pytest.approx([NAN, NAN, NAN, NAN, 3, 0, 5, 2], nan_ok=True)
    assert v["suma_2"].tolist() == pytest.approx([NAN, NAN, 3, 5, 7, 9, 8, 5], nan_ok=True)  # W-2 + W-1: 3+0, 0+5, 5+2...
    assert v["suma_4"].tolist() == pytest.approx([NAN, NAN, NAN, NAN, 10, 14, 15, 14], nan_ok=True)


def test_semana_las_primeras_4_semanas_quedan_faltantes_y_se_excluyen() -> None:
    v = vr.construir_variables(panel_conteos(SEMANAS, "semana"), "semana")
    historia = ["rezago_1", "rezago_2", "rezago_4", "suma_2", "suma_4"]
    assert v.loc[:3, "rezago_4"].isna().all() and v.loc[:3, "suma_4"].isna().all()  # semanas 0 a 3: sin 4 semanas previas
    assert v[historia].iloc[4:].notna().all().all()  # desde la quinta semana todo existe
    completas, descartadas = vr.descartar_sin_historia(v, "semana")
    assert descartadas == 4 and completas["periodo"].min() == v.loc[4, "periodo"]


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_cambiar_o_anadir_robos_del_periodo_w_no_modifica_las_variables_de_w(granularidad: str) -> None:
    robos = [t % 3 for t in range(45)]  # el periodo 30 vale 0: se le añaden robos
    a = vr.construir_variables(panel_conteos(robos, granularidad), granularidad)
    for nuevo in (robos[30] + 9, 0):  # añadir robos y, de paso, dejarlo como estaba
        alterados = robos.copy()
        alterados[30] = nuevo
        b = vr.construir_variables(panel_conteos(alterados, granularidad), granularidad)
        pd.testing.assert_series_equal(a.loc[30, COLUMNAS[granularidad]], b.loc[30, COLUMNAS[granularidad]])
    cambiados = robos.copy()
    cambiados[30] += 9
    siguiente = vr.construir_variables(panel_conteos(cambiados, granularidad), granularidad).loc[31, "rezago_1"]
    assert siguiente == robos[30] + 9  # el periodo siguiente sí ve el cambio


@pytest.mark.parametrize("borrado", [0.0, np.nan], ids=["ceros", "faltantes"])
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_borrar_los_datos_desde_w_no_cambia_las_variables_de_w(granularidad: str, borrado: float) -> None:
    robos = [(7 * t + 3) % 5 for t in range(45)]
    w = 33
    completo = vr.construir_variables(panel_conteos(robos, granularidad), granularidad)
    recortado = panel_conteos(robos, granularidad)
    recortado.loc[w:, "robos"] = borrado  # se borran los conteos desde W en adelante (la fila W sigue para tener variables)
    recalculado = vr.construir_variables(recortado, granularidad)
    pd.testing.assert_frame_equal(completo.loc[:w, COLUMNAS[granularidad]], recalculado.loc[:w, COLUMNAS[granularidad]])


# ---------- memoria larga (SC-011, D30) ----------
@pytest.mark.parametrize("granularidad,h", [(g, h) for g in config.GRANULARIDADES for h in (1, 3)])
def test_la_memoria_larga_no_ve_el_origen_ni_lo_posterior(granularidad: str, h: int) -> None:
    """Alterar el conteo del periodo D y de los posteriores no cambia ninguna variable de D con origen t-h; sí cambia con lo anterior al origen."""
    n, paso = 450, ("D" if granularidad == "dia" else "7D")
    robos = (np.arange(n) * 7 % 5).tolist()
    panel = pd.DataFrame({"id_colonia": 1, "periodo": pd.date_range("2024-01-01", periods=n, freq=paso), "robos": robos})
    d = 400
    alterado = panel.assign(robos=[r if i < d - h + 1 else 99 for i, r in enumerate(robos)])  # cambia todo desde el primer periodo posterior al origen de D
    a, b = (vr.variables_largas(p, granularidad, h).set_index("periodo").loc[panel["periodo"][d]] for p in (panel, alterado))
    pd.testing.assert_series_equal(a, b)
    antes = panel.assign(robos=[99 if i == d - h else r for i, r in enumerate(robos)])  # el conteo del propio origen sí entra
    c = vr.variables_largas(antes, granularidad, h).set_index("periodo").loc[panel["periodo"][d]]
    assert not a.equals(c)


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_la_media_larga_es_el_promedio_de_los_periodos_anteriores(granularidad: str) -> None:
    n, paso = 120, ("D" if granularidad == "dia" else "7D")
    robos = (np.arange(n) * 3 % 4).tolist()
    panel = pd.DataFrame({"id_colonia": 1, "periodo": pd.date_range("2024-01-01", periods=n, freq=paso), "robos": robos})
    w = config.VENTANAS_LARGAS[granularidad][0]
    v = vr.variables_largas(panel, granularidad).set_index("periodo")
    assert v[f"media_{w}"].iloc[w + 5] == pytest.approx(np.mean(robos[5:w + 5]))  # los w periodos que terminan en D-1
    assert list(vr.variables_largas(panel, granularidad).columns) == ["periodo", "id_colonia", *vr.columnas_largas(granularidad)]
