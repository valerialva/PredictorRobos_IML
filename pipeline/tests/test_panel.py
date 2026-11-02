import pandas as pd
import pytest

from pipeline import config
from pipeline.panel import construir_panel, hash_panel, periodo_de


def registros(*filas: tuple[str, int | None, str]) -> pd.DataFrame:
    return pd.DataFrame(
        [{"fecha_hecho": pd.Timestamp(f), "id_colonia": c, "estado_colonia": e, "id_tipo_robo": 1, "forma_accion": None}
         for f, c, e in filas]
    )


# Lunes 2026-01-05 a domingo 2026-01-11, y lunes 2026-01-12 (miércoles 14 es la fecha más reciente)
DATOS = registros(
    ("2026-01-05", 10, "VALIDADA"),
    ("2026-01-11", 10, "VALIDADA"),
    ("2026-01-12", 20, "VALIDADA"),
    ("2026-01-14", 20, "VALIDADA"),
    ("2026-01-06", None, "SIN_COLONIA"),
    ("2026-01-07", None, "AMBIGUA"),
)


@pytest.mark.parametrize("granularidad,periodos,en_panel", [("dia", 10, 4), ("semana", 1, 2)])
def test_malla_completa_con_ceros(granularidad: str, periodos: int, en_panel: int) -> None:
    panel, reporte = construir_panel(DATOS, granularidad)
    assert len(panel) == 2 * periodos  # colonias 10 y 20 x periodos completos
    assert reporte["periodos"] == periodos
    assert panel["robos"].sum() == en_panel == reporte["registros_en_panel"]
    assert (panel["robos"] == 0).any()


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_excluye_sin_colonia_y_ambigua_y_lo_reporta(granularidad: str) -> None:
    panel, reporte = construir_panel(DATOS, granularidad)
    assert set(panel["id_colonia"]) == {10, 20}
    assert reporte["excluidos_sin_colonia"] == 2
    assert reporte["excluidos_por_estado"] == {"SIN_COLONIA": 1, "AMBIGUA": 1}


def test_semana_iso_va_de_lunes_a_domingo() -> None:
    fechas = pd.Series(pd.to_datetime(["2026-01-05", "2026-01-11", "2026-01-12"]))
    assert list(periodo_de(fechas, "semana")) == list(pd.to_datetime(["2026-01-05", "2026-01-05", "2026-01-12"]))
    assert list(periodo_de(fechas, "dia")) == list(fechas)


def test_semana_incompleta_se_descarta_y_se_reporta() -> None:
    _, reporte = construir_panel(DATOS, "semana")
    assert reporte["registros_en_periodo_incompleto"] == 2  # los de la semana que empieza el 12
    _, reporte_dia = construir_panel(DATOS, "dia")
    assert reporte_dia["registros_en_periodo_incompleto"] == 0


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_hash_estable_y_sensible_al_contenido(granularidad: str) -> None:
    panel, _ = construir_panel(DATOS, granularidad)
    otro = panel.copy()
    otro.loc[0, "robos"] += 1
    assert hash_panel(panel) == hash_panel(panel.copy())
    assert hash_panel(panel) != hash_panel(otro)


def test_sin_registros_validos_falla() -> None:
    with pytest.raises(ValueError):
        construir_panel(registros(("2026-01-05", None, "SIN_COLONIA")), "dia")


def serie_mensual(registros_por_mes: dict[str, int]) -> pd.DataFrame:
    filas = [(f"{mes}-{1 + i % 28:02d}", 10, "VALIDADA") for mes, n in registros_por_mes.items() for i in range(n)]
    return registros(*filas)


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_corte_automatico_ignora_el_mes_final_casi_vacio(granularidad: str) -> None:
    datos = serie_mensual({"2026-01": 60, "2026-02": 60, "2026-03": 56, "2026-04": 2})
    panel, reporte = construir_panel(datos, granularidad)
    assert reporte["corte_automatico"] is True
    assert reporte["corte"] == "2026-03-28"
    assert reporte["registros_despues_del_corte"] == 2
    assert panel["periodo"].max() <= pd.Timestamp("2026-03-28")


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_hasta_explicito_manda_sobre_el_automatico(granularidad: str) -> None:
    datos = serie_mensual({"2026-01": 60, "2026-02": 60, "2026-03": 60})
    panel, reporte = construir_panel(datos, granularidad, hasta="2026-02-28")
    assert reporte["corte_automatico"] is False and reporte["corte"] == "2026-02-28"
    assert reporte["registros_despues_del_corte"] == 60
    assert panel["periodo"].max() <= pd.Timestamp("2026-02-28")
    assert reporte["registros_en_panel"] + reporte["registros_en_periodo_incompleto"] == 120


def test_hasta_anterior_a_todos_los_datos_falla() -> None:
    with pytest.raises(ValueError):
        construir_panel(DATOS, "dia", hasta="2025-12-31")
