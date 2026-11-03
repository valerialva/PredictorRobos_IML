import pandas as pd
import pytest

from pipeline import config
from pipeline.etiqueta import cortes, etiquetar


def panel_de(robos: list[int]) -> pd.DataFrame:
    return pd.DataFrame({"id_colonia": range(len(robos)), "periodo": pd.Timestamp("2026-01-05"), "robos": robos})


def test_20_por_ciento_superior_entre_las_colonias_con_robo() -> None:
    granularidad = "semana"
    # Con robo hay 10 colonias: [1]*8 + [3, 5]; el percentil 80 de esas 10 es 3 (no 0, como sobre las 100 colonias)
    salida = etiquetar(panel_de([0] * 90 + [1] * 8 + [3, 5]), granularidad)
    assert salida["etiqueta"].tolist() == [0] * 98 + [1, 1]
    assert etiquetar(panel_de([0, 0, 0, 0, 0, 0, 0, 0, 3, 5]), granularidad)["etiqueta"].tolist() == [0] * 9 + [1]  # 20 % de 2 colonias: la mayor


def test_los_ceros_no_diluyen_el_corte() -> None:
    granularidad = "semana"
    pocas = etiquetar(panel_de([0] * 90 + [1] * 8 + [2, 3]), granularidad)
    muchas = etiquetar(panel_de([0] * 10 + [1] * 8 + [2, 3]), granularidad)  # misma cola con menos ceros
    assert pocas["etiqueta"].sum() == muchas["etiqueta"].sum() == 2  # solo las colonias con 2 y 3 robos


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_exige_al_menos_un_robo(granularidad: str) -> None:
    salida = etiquetar(panel_de([0] * 9 + [1]), granularidad)
    assert salida["etiqueta"].tolist() == [0] * 9 + [1]
    assert etiquetar(panel_de([0] * 10), granularidad)["etiqueta"].sum() == 0  # periodo sin robos: sin positivos


def test_el_corte_es_por_periodo() -> None:
    granularidad = "semana"
    panel = pd.concat([panel_de([0] * 8 + [3, 5]), panel_de([0] * 8 + [50, 90]).assign(periodo=pd.Timestamp("2026-01-12"))])
    salida = etiquetar(panel.reset_index(drop=True), granularidad)
    assert salida.groupby("periodo")["etiqueta"].sum().tolist() == [1, 1]  # la mayor de las 2 colonias con robo


def test_granularidad_invalida() -> None:
    with pytest.raises(ValueError):
        etiquetar(panel_de([1, 2]), "mes")


# ---- Regla semanal sobre el panel semanal real (registros -> panel -> etiqueta) ----
def registros_semanales(conteos: dict[int, tuple[int, int]]) -> pd.DataFrame:
    """Colonia -> (robos de la semana del 2025-12-29, robos de la semana del 2026-01-05). Un robo por día desde el lunes."""
    filas = []
    for colonia, (a, b) in conteos.items():
        fechas = [pd.Timestamp("2025-12-29") + pd.to_timedelta(k, unit="D") for k in range(a)]
        fechas += [pd.Timestamp("2026-01-05") + pd.to_timedelta(k, unit="D") for k in range(b)]
        filas += [{"fecha_hecho": f, "id_colonia": colonia, "estado_colonia": "VALIDADA", "id_tipo_robo": 1,
                   "tipo_robo": "ROBO A CASA HABITACIÓN", "forma_accion": "SIN_VIOLENCIA"} for f in fechas]
    # el panel semanal solo conserva semanas completas: un robo de la colonia 0 el domingo final (2026-01-11)
    filas += [{"fecha_hecho": pd.Timestamp(f), "id_colonia": 0, "estado_colonia": "VALIDADA", "id_tipo_robo": 1,
               "tipo_robo": "ROBO A CASA HABITACIÓN", "forma_accion": "SIN_VIOLENCIA"} for f in ("2026-01-11",)]
    return pd.DataFrame(filas)


def test_regla_semanal_con_el_panel_semanal() -> None:
    from pipeline.panel import construir_panel
    # Semana 1: 10 colonias con [1]*8 + [3, 5] robos -> el corte (percentil 80 entre ellas) es 3: quedan las de 3 y 5.
    # Semana 2: solo la colonia 0 tiene robos -> es la única con robo y queda como positiva.
    semana1 = {c: 1 for c in range(8)} | {8: 3, 9: 5}
    conteos = {c: (n, 1 if c == 0 else 0) for c, n in semana1.items()}  # semana 2: solo la colonia 0 tiene robos
    panel, _ = construir_panel(registros_semanales(conteos), "semana", hasta="2026-01-11")
    etiquetado = etiquetar(panel, "semana")
    assert list(etiquetado["periodo"].drop_duplicates()) == [pd.Timestamp("2025-12-29"), pd.Timestamp("2026-01-05")]
    por_semana = etiquetado.pivot(index="id_colonia", columns="periodo", values="etiqueta")
    assert por_semana[pd.Timestamp("2025-12-29")].tolist() == [0] * 8 + [1, 1]
    assert por_semana[pd.Timestamp("2026-01-05")].tolist() == [1] + [0] * 9  # solo la colonia 0 tuvo robos


def test_dia_es_haber_tenido_robo() -> None:
    """D17: en el panel diario casi todas las colonias con robo tienen 1, así que el 20 % no distingue a nadie."""
    salida = etiquetar(panel_de([0] * 90 + [1] * 8 + [3, 5]), "dia")
    assert salida["etiqueta"].tolist() == [0] * 90 + [1] * 10
    panel = pd.concat([panel_de([0] * 4 + [1, 2]), panel_de([0] * 6).assign(periodo=pd.Timestamp("2026-01-12"))])
    assert cortes(panel, "dia").to_dict() == {pd.Timestamp("2026-01-05"): 1}  # el periodo sin robos no tiene corte


def test_cortes_por_periodo_son_conteos_reales_de_colonias_con_robo() -> None:
    segundo = panel_de([0] * 9 + [1]).assign(periodo=pd.Timestamp("2026-01-12"))
    sin_robos = panel_de([0] * 10).assign(periodo=pd.Timestamp("2026-01-19"))
    panel = pd.concat([panel_de([1] * 8 + [3, 5]), segundo, sin_robos])
    assert cortes(panel, "semana").to_dict() == {pd.Timestamp("2026-01-05"): 3, pd.Timestamp("2026-01-12"): 1}  # sin robos: sin corte
