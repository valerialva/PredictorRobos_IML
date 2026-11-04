"""SC-008 L3: modelos directos por grupo de horizonte. Con `pasos` = h, la fila del periodo t usa solo datos hasta t-h (el origen)."""
import numpy as np
import pandas as pd
import pytest

from pipeline import baseline as bl
from pipeline import config, horizonte, modelos
from pipeline import variables as vr

PASOS = {"dia": (1, 3, 7), "semana": (1, 2, 5)}
CASOS = [(g, h) for g in config.GRANULARIDADES for h in PASOS[g]]


def panel_conteos(robos: list[int], granularidad: str, colonia: int = 1) -> pd.DataFrame:
    paso = "D" if granularidad == "dia" else "7D"  # 2026-01-05 es lunes
    return pd.DataFrame({"id_colonia": colonia, "periodo": pd.date_range("2026-01-05", periods=len(robos), freq=paso), "robos": robos})


ROBOS = [(t * 7) % 5 + 1 for t in range(80)]


# ---------- variables con origen t-h ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_pasos_1_es_el_comportamiento_de_siempre(granularidad: str) -> None:
    p = panel_conteos(ROBOS, granularidad)
    pd.testing.assert_frame_equal(vr.construir_variables(p, granularidad, pasos=1), vr.construir_variables(p, granularidad))


@pytest.mark.parametrize("granularidad,h", CASOS)
def test_rezagos_y_sumas_cuentan_desde_el_origen_t_menos_h(granularidad: str, h: int) -> None:
    v = vr.construir_variables(panel_conteos(ROBOS, granularidad), granularidad, pasos=h)
    n = len(ROBOS)
    for k in config.REZAGOS[granularidad]:  # rezago k = el conteo k-1 periodos antes del origen
        esperado = [ROBOS[t - k - h + 1] if t - k - h + 1 >= 0 else np.nan for t in range(n)]
        np.testing.assert_array_equal(v[f"rezago_{k}"].to_numpy(), esperado)
    for w in config.VENTANAS[granularidad]:  # suma de w periodos que terminan en el origen
        esperado = [sum(ROBOS[t - h - w + 1:t - h + 1]) if t - h - w + 1 >= 0 else np.nan for t in range(n)]
        np.testing.assert_array_equal(v[f"suma_{w}"].to_numpy(), esperado)


@pytest.mark.parametrize("granularidad,h", CASOS)
def test_cambiar_los_datos_posteriores_al_origen_no_altera_las_variables_de_t(granularidad: str, h: int) -> None:
    t = 50
    alterados = ROBOS.copy()
    for i in range(t - h + 1, len(alterados)):  # todo lo posterior al origen t-h
        alterados[i] += 7
    a = vr.construir_variables(panel_conteos(ROBOS, granularidad), granularidad, pasos=h)
    b = vr.construir_variables(panel_conteos(alterados, granularidad), granularidad, pasos=h)
    columnas = vr.columnas_variables(granularidad)
    pd.testing.assert_series_equal(a.loc[t, columnas], b.loc[t, columnas])


def test_columnas_con_pasos_agrega_la_variable_al_final() -> None:
    for g in config.GRANULARIDADES:
        assert vr.columnas_variables(g, con_pasos=True) == [*vr.columnas_variables(g), "pasos"]
        assert "pasos" not in vr.columnas_variables(g)


# ---------- baselines con origen t-h ----------
@pytest.mark.parametrize("granularidad,h", CASOS)
def test_media_movil_termina_en_el_origen(granularidad: str, h: int) -> None:
    ventana = config.VENTANA_BASELINE[granularidad]
    m = bl.media_movil(panel_conteos(ROBOS, granularidad), granularidad, pasos=h).to_numpy()
    for t in (0, h, 30, 60):
        previos = ROBOS[max(0, t - h - ventana + 1):t - h + 1] if t - h >= 0 else []
        assert m[t] == pytest.approx(np.mean(previos) if previos else 0.0)


@pytest.mark.parametrize("h", (1, 3, 7, 8, 15))
def test_mismo_dia_de_la_semana_solo_usa_dias_hasta_el_origen(h: int) -> None:
    m = bl.mismo_dia_semana(panel_conteos(ROBOS, "dia"), "dia", pasos=h).to_numpy()
    t = 70
    j0 = -(-h // 7)  # primer múltiplo de 7 que no pasa del origen t-h
    previos = [ROBOS[t - 7 * j] for j in range(j0, j0 + bl.SEMANAS_MISMO_DIA) if t - 7 * j >= 0]
    assert m[t] == pytest.approx(np.mean(previos))


@pytest.mark.parametrize("granularidad,h", CASOS)
def test_los_baselines_no_ven_datos_posteriores_al_origen(granularidad: str, h: int) -> None:
    t = 50
    alterados = ROBOS.copy()
    for i in range(t - h + 1, len(alterados)):
        alterados[i] += 9
    columnas = [c for c in bl.agregar_baselines(vr.construir_variables(panel_conteos(ROBOS, granularidad), granularidad),
                                                panel_conteos(ROBOS, granularidad), granularidad, pasos=h).columns if c.startswith("baseline_")]
    a, b = (bl.agregar_baselines(vr.construir_variables(panel_conteos(r, granularidad), granularidad, pasos=h), panel_conteos(r, granularidad),
                                 granularidad, pasos=h) for r in (ROBOS, alterados))
    columnas = [c for c in columnas if c != "baseline_aleatorio"]  # el azar no depende de los datos
    pd.testing.assert_series_equal(a.loc[t, columnas], b.loc[t, columnas])


# ---------- grupos de horizonte ----------
@pytest.mark.parametrize("granularidad,maximo", [("dia", 70), ("semana", 10)])
def test_los_grupos_cubren_de_1_al_maximo_sin_huecos_ni_traslapes(granularidad: str, maximo: int) -> None:
    pasos = [h for a, b in config.GRUPOS_HORIZONTE[granularidad] for h in range(a, b + 1)]
    assert pasos == list(range(1, maximo + 1))


def test_el_grupo_de_un_paso_se_busca_por_su_horizonte() -> None:
    assert horizonte.grupo_de("dia", 1) == (1, 1) and horizonte.grupo_de("dia", 20) == (15, 28) and horizonte.grupo_de("semana", 10) == (7, 10)
    with pytest.raises(ValueError):
        horizonte.grupo_de("dia", 71)


@pytest.mark.parametrize("grupo", [(1, 1), (2, 7), (29, 70)])
def test_la_muestra_de_pasos_incluye_los_extremos_y_no_pasa_del_maximo(grupo: tuple[int, int]) -> None:
    m = horizonte.pasos_muestra(grupo)
    assert m == sorted(set(m)) and m[0] == grupo[0] and m[-1] == grupo[1] and len(m) <= config.PASOS_MUESTRA
    assert horizonte.pasos_muestra(grupo) == m  # determinista


# ---------- variables apiladas del grupo ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_apilar_trae_una_fila_por_colonia_periodo_y_paso(granularidad: str) -> None:
    p = pd.concat([panel_conteos(ROBOS, granularidad, colonia=c) for c in (1, 2)], ignore_index=True)
    v = horizonte.variables_por_pasos(p, granularidad, [1, 3])
    assert len(v) == 2 * len(ROBOS) * 2 and set(v["pasos"]) == {1, 3}
    assert not v.duplicated(["id_colonia", "periodo", "pasos"]).any()
    assert {"baseline_media_movil", "baseline_aleatorio"} <= set(v.columns)
    uno = v[v["pasos"] == 3].drop(columns="pasos").reset_index(drop=True)  # cada paso coincide con construirlo solo
    solo = vr.agregar_largas(bl.agregar_baselines(vr.construir_variables(p, granularidad, pasos=3), p, granularidad, pasos=3), p, granularidad, 3)
    pd.testing.assert_frame_equal(uno, solo[uno.columns].reset_index(drop=True))


# ---------- un modelo por grupo ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_un_modelo_se_entrena_con_pasos_apilados_y_puntua_cada_paso(granularidad: str) -> None:
    rng = np.random.default_rng(0)
    p = pd.concat([panel_conteos(rng.poisson(1.0, 120).tolist(), granularidad, colonia=c) for c in range(8)], ignore_index=True)
    v = horizonte.variables_por_pasos(p, granularidad, [2, 5]).dropna(subset=vr.columnas_variables(granularidad, con_pasos=True))
    v = v.assign(etiqueta=(v["robos"] > 1).astype(int))
    columnas = modelos.columnas_modelo(granularidad, con_pasos=True)
    assert columnas[-1] == "pasos"
    registro: dict = {}
    puntaje = modelos.candidato("POISSON", granularidad, {"alpha": 1.0}, registro, con_pasos=True)(v, v)
    assert len(puntaje) == len(v) and registro["columnas"] == columnas and puntaje.notna().all()
