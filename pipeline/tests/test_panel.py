import pandas as pd
import pytest

from pipeline import config
from pipeline.panel import CONSULTA, construir_panel, hash_panel, periodo_de


NOMBRES_TIPO = {1: "ROBO A CASA HABITACIÓN", 2: "ROBO A MOTOCICLETA", 3: "ROBO A NEGOCIO", 4: "ROBO A TRANSEÚNTE",
                5: "ROBO DE AUTOPARTES", 6: "ROBO DE VEHÍCULO", 7: "ROBOS DIVERSOS"}
COLUMNAS_TIPO = ["robos_tipo_casa_habitacion", "robos_tipo_motocicleta", "robos_tipo_negocio", "robos_tipo_transeunte",
                 "robos_tipo_autopartes", "robos_tipo_vehiculo", "robos_tipo_diversos"]


def registros(*filas: tuple) -> pd.DataFrame:
    """Cada fila: (fecha, id_colonia, estado[, id_tipo_robo[, forma_accion]]); por defecto tipo 1 y SIN_VIOLENCIA."""
    salida = []
    for fila in filas:
        tipo = fila[3] if len(fila) > 3 else 1
        forma = fila[4] if len(fila) > 4 else "SIN_VIOLENCIA"
        salida.append({"fecha_hecho": pd.Timestamp(fila[0]), "id_colonia": fila[1], "estado_colonia": fila[2],
                       "id_tipo_robo": tipo, "tipo_robo": NOMBRES_TIPO[tipo], "forma_accion": forma})
    return pd.DataFrame(salida)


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


# Dos semanas completas (lunes 2026-01-05 a domingo 2026-01-18), los 7 tipos y conteos conocidos
V, S = "CON_VIOLENCIA", "SIN_VIOLENCIA"
DATOS_TIPOS = registros(
    ("2026-01-05", 10, "VALIDADA", 1, V), ("2026-01-05", 10, "VALIDADA", 3, S), ("2026-01-07", 10, "VALIDADA", 7, S),
    ("2026-01-12", 10, "VALIDADA", 2, V), ("2026-01-06", 20, "VALIDADA", 4, S), ("2026-01-14", 20, "VALIDADA", 5, V),
    ("2026-01-18", 20, "VALIDADA", 6, S),
    ("2026-01-08", None, "SIN_COLONIA", 1, V), ("2026-01-09", None, "AMBIGUA", 2, S),
)
COLUMNAS = ["id_colonia", "periodo", "robos", *COLUMNAS_TIPO, "robos_con_violencia", "robos_sin_violencia"]


def esperado(filas: dict[tuple[int, str], dict[str, int]], granularidad: str) -> pd.DataFrame:
    """Panel completo esperado: ceros salvo los conteos indicados por (colonia, periodo)."""
    periodos = pd.date_range("2026-01-05", "2026-01-18", freq="D" if granularidad == "dia" else "7D")
    malla = pd.MultiIndex.from_product([[10, 20], periodos], names=["id_colonia", "periodo"]).to_frame(index=False)
    for columna in COLUMNAS[2:]:
        malla[columna] = 0
    for (colonia, fecha), conteos in filas.items():
        for columna, n in conteos.items():
            malla.loc[(malla["id_colonia"] == colonia) & (malla["periodo"] == pd.Timestamp(fecha)), columna] = n
    return malla


CONTEOS = {
    "dia": {
        (10, "2026-01-05"): {"robos": 2, "robos_tipo_casa_habitacion": 1, "robos_tipo_negocio": 1, "robos_con_violencia": 1, "robos_sin_violencia": 1},
        (10, "2026-01-07"): {"robos": 1, "robos_tipo_diversos": 1, "robos_sin_violencia": 1},
        (10, "2026-01-12"): {"robos": 1, "robos_tipo_motocicleta": 1, "robos_con_violencia": 1},
        (20, "2026-01-06"): {"robos": 1, "robos_tipo_transeunte": 1, "robos_sin_violencia": 1},
        (20, "2026-01-14"): {"robos": 1, "robos_tipo_autopartes": 1, "robos_con_violencia": 1},
        (20, "2026-01-18"): {"robos": 1, "robos_tipo_vehiculo": 1, "robos_sin_violencia": 1},
    },
    "semana": {
        (10, "2026-01-05"): {"robos": 3, "robos_tipo_casa_habitacion": 1, "robos_tipo_negocio": 1, "robos_tipo_diversos": 1,
                             "robos_con_violencia": 1, "robos_sin_violencia": 2},
        (20, "2026-01-05"): {"robos": 1, "robos_tipo_transeunte": 1, "robos_sin_violencia": 1},
        (10, "2026-01-12"): {"robos": 1, "robos_tipo_motocicleta": 1, "robos_con_violencia": 1},
        (20, "2026-01-12"): {"robos": 2, "robos_tipo_autopartes": 1, "robos_tipo_vehiculo": 1,
                             "robos_con_violencia": 1, "robos_sin_violencia": 1},
    },
}


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_columnas_y_conteos_conocidos(granularidad: str) -> None:
    panel, _ = construir_panel(DATOS_TIPOS, granularidad)
    assert list(panel.columns) == COLUMNAS
    pd.testing.assert_frame_equal(
        panel.reset_index(drop=True), esperado(CONTEOS[granularidad], granularidad), check_dtype=False)


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_total_es_suma_de_tipos_y_de_formas(granularidad: str) -> None:
    panel, _ = construir_panel(DATOS_TIPOS, granularidad)
    assert (panel["robos"] == panel[COLUMNAS_TIPO].sum(axis=1)).all()
    assert (panel["robos"] == panel["robos_con_violencia"] + panel["robos_sin_violencia"]).all()


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_sin_forma_accion_cuenta_en_el_total_y_se_reporta(granularidad: str) -> None:
    datos = pd.concat([DATOS_TIPOS, registros(("2026-01-10", 10, "VALIDADA", 3, None))], ignore_index=True)
    panel, reporte = construir_panel(datos, granularidad)
    assert reporte["registros_sin_forma_accion"] == 1
    assert panel["robos"].sum() == 8 and panel["robos_tipo_negocio"].sum() == 2
    assert (panel["robos_con_violencia"] + panel["robos_sin_violencia"]).sum() == 7


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_reporta_registros_fuera_del_modelo(granularidad: str) -> None:
    _, reporte = construir_panel(DATOS_TIPOS, granularidad)
    assert reporte["excluidos_sin_colonia"] == 2
    assert reporte["excluidos_por_estado"] == {"SIN_COLONIA": 1, "AMBIGUA": 1}


def test_la_consulta_lee_solo_la_vista() -> None:
    assert "v_accidentes_activos" in CONSULTA and "robo_reportado" not in CONSULTA
