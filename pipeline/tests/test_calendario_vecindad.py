"""SC-008 L4: variables de calendario (de la fecha predicha, que se conoce de antemano) y de vecindad (conteos de las colonias cercanas con origen t-h)."""
import numpy as np
import pandas as pd
import pytest

from pipeline import calendario, config, vecindad
from pipeline import variables as vr


def variables_de(fechas: list[str]) -> pd.DataFrame:
    return pd.DataFrame({"id_colonia": 1, "periodo": pd.to_datetime(fechas)})


# ---------- calendario ----------
def test_festivos_de_mexico_del_2026() -> None:
    esperado = {"2026-01-01", "2026-02-02", "2026-03-16", "2026-05-01", "2026-09-16", "2026-11-16", "2026-12-25"}
    assert {str(f.date()) for f in calendario.festivos(2026)} == esperado  # primer lunes de febrero, tercero de marzo y de noviembre


def test_calendario_diario_con_fechas_conocidas() -> None:
    v = calendario.agregar_calendario(variables_de(["2026-01-01", "2025-12-31", "2026-05-02", "2026-01-15", "2026-01-31", "2026-01-20"]), "dia")
    assert list(v[calendario.columnas("dia")].columns) == ["fin_de_semana", "quincena", "festivo", "vispera_festivo", "semana_del_mes"]
    assert v["festivo"].tolist() == [1, 0, 0, 0, 0, 0]
    assert v["vispera_festivo"].tolist() == [0, 1, 0, 0, 0, 0]  # solo el 31 de dic. es víspera de festivo (1 de enero)
    assert v["fin_de_semana"].tolist() == [0, 0, 1, 0, 1, 0]
    assert v["quincena"].tolist() == [0, 1, 0, 1, 1, 0]  # día 15 y último día del mes (2025-12-31 es fin de mes)
    assert v["semana_del_mes"].tolist() == [1, 5, 1, 3, 5, 3]


def test_calendario_semanal_con_semanas_conocidas() -> None:
    v = calendario.agregar_calendario(variables_de(["2026-02-02", "2026-01-12", "2025-12-29", "2026-06-01"]), "semana")
    assert list(v[calendario.columnas("semana")].columns) == ["festivos_en_semana", "quincenas_en_semana", "semana_del_mes"]
    assert v["festivos_en_semana"].tolist() == [1, 0, 1, 0]  # 2 feb; ninguno; 1 ene; ninguno
    assert v["quincenas_en_semana"].tolist() == [0, 1, 1, 0]  # día 15 en la del 12 de enero; el 31 de dic. en la del 29


def test_el_calendario_no_depende_de_los_conteos() -> None:
    a = variables_de(["2026-03-01", "2026-03-02"]).assign(robos=[1, 9])
    b = a.assign(robos=[7, 0])
    pd.testing.assert_frame_equal(calendario.agregar_calendario(a, "dia").drop(columns="robos"), calendario.agregar_calendario(b, "dia").drop(columns="robos"))


# ---------- vecindad ----------
COORDENADAS = pd.DataFrame({"id_colonia": [1, 2, 3, 4], "latitud": [21.10, 21.11, 21.12, 21.30], "longitud": [-101.6] * 4})


def test_los_vecinos_son_los_k_mas_cercanos_sin_la_propia_colonia() -> None:
    v = vecindad.vecinos(COORDENADAS, k=2)
    assert v[1] == [2, 3] and v[2] == [1, 3] and v[3] == [2, 1] and v[4] == [3, 2]


def test_con_k_mayor_que_las_colonias_salen_todas_las_demas() -> None:
    assert vecindad.vecinos(COORDENADAS, k=10)[1] == [2, 3, 4]


def panel_de(robos_por_colonia: dict[int, list[int]], granularidad: str) -> pd.DataFrame:
    paso = "D" if granularidad == "dia" else "7D"
    return pd.concat([pd.DataFrame({"id_colonia": c, "periodo": pd.date_range("2026-01-05", periods=len(r), freq=paso), "robos": r})
                      for c, r in robos_por_colonia.items()], ignore_index=True)


ROBOS = {1: [(t * 3) % 4 for t in range(60)], 2: [(t * 5) % 7 for t in range(60)], 3: [(t * 2) % 5 for t in range(60)]}


@pytest.mark.parametrize("granularidad,h", [(g, h) for g in config.GRANULARIDADES for h in (1, 3)])
def test_la_suma_de_los_vecinos_termina_en_el_origen(granularidad: str, h: int) -> None:
    panel = panel_de(ROBOS, granularidad)
    v = vr.construir_variables(panel, granularidad, pasos=h)
    r = vecindad.agregar_vecindad(v, panel, granularidad, {1: [2, 3], 2: [1, 3], 3: [1, 2]}, pasos=h)
    assert vecindad.columnas(granularidad) == [*(f"vec_suma_{w}" for w in config.VENTANAS[granularidad]), "sin_vecinos"]
    t = 40
    for w in config.VENTANAS[granularidad]:
        esperado = sum(sum(ROBOS[c][t - h - w + 1:t - h + 1]) for c in (2, 3))
        assert r[(r["id_colonia"] == 1)].iloc[t][f"vec_suma_{w}"] == esperado
    assert (r["sin_vecinos"] == 0).all()


@pytest.mark.parametrize("granularidad,h", [(g, h) for g in config.GRANULARIDADES for h in (1, 3)])
def test_cambiar_los_vecinos_despues_del_origen_no_altera_la_variable(granularidad: str, h: int) -> None:
    t = 40
    alterados = {c: [x + (5 if i > t - h else 0) for i, x in enumerate(r)] for c, r in ROBOS.items()}
    vecinos = {1: [2, 3], 2: [1, 3], 3: [1, 2]}
    a, b = (vecindad.agregar_vecindad(vr.construir_variables(panel_de(r, granularidad), granularidad, pasos=h), panel_de(r, granularidad), granularidad, vecinos, pasos=h)
            for r in (ROBOS, alterados))
    columnas = vecindad.columnas(granularidad)
    pd.testing.assert_series_equal(a[a["id_colonia"] == 1].iloc[t][columnas], b[b["id_colonia"] == 1].iloc[t][columnas])


def test_una_colonia_sin_vecinos_queda_en_cero_y_marcada() -> None:
    panel = panel_de(ROBOS, "dia")
    r = vecindad.agregar_vecindad(vr.construir_variables(panel, "dia"), panel, "dia", {1: [2, 3], 2: [1, 3]}, pasos=1)  # la 3 no tiene coordenadas
    tres = r[r["id_colonia"] == 3]
    assert (tres["sin_vecinos"] == 1).all() and (tres[["vec_suma_7", "vec_suma_14"]].fillna(0) == 0).all().all()
    assert (r[r["id_colonia"] != 3]["sin_vecinos"] == 0).all()


# ---------- catálogo de columnas ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_las_columnas_ampliadas_van_despues_de_las_de_siempre_y_antes_de_pasos(granularidad: str) -> None:
    base = vr.columnas_variables(granularidad)
    amplia = vr.columnas_variables(granularidad, ampliadas=True)
    assert amplia == [*base, *calendario.columnas(granularidad), *vecindad.columnas(granularidad)]
    assert vr.columnas_variables(granularidad, con_pasos=True, ampliadas=True) == [*amplia, "pasos"]
    assert vr.columnas_variables(granularidad) == base and "pasos" not in amplia  # el catálogo de D18 no cambia
