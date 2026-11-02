import pandas as pd
import pytest

from pipeline import config
from pipeline.diagnostico import dispersion


def panel_de(robos_por_periodo: dict[str, list[int]]) -> pd.DataFrame:
    filas = [{"id_colonia": c, "periodo": pd.Timestamp(p), "robos": n}
             for p, robos in robos_por_periodo.items() for c, n in enumerate(robos)]
    return pd.DataFrame(filas)


# Periodo 1 (2025): 10 colonias con [1]*8 + [3, 5] -> corte 3, positivos: las de 3 y 5 (el corte se aplica).
# Periodo 2 (2026): una sola colonia con 1 robo -> corte 1: todas las colonias con robo son positivas.
PANEL = panel_de({"2025-12-29": [1] * 8 + [3, 5], "2026-01-05": [0] * 9 + [1]})


def test_dispersion_diaria_la_etiqueta_es_haber_tenido_robo() -> None:
    d = dispersion(PANEL, "dia")
    assert d["positivos_promedio_por_periodo"] == 5.5  # (10 + 1) / 2: todas las colonias con robo
    assert d["tasa_positivos"] == pytest.approx(55.0)
    assert d["tasa_positivos_por_anio"] == pytest.approx({2025: 100.0, 2026: 10.0})
    assert d["periodos_con_corte_aplicado"] == 0 and d["corte_maximo"] == 1


def test_dispersion_semanal_con_valores_conocidos() -> None:
    granularidad = "semana"
    d = dispersion(PANEL, granularidad)
    assert d["filas"] == 20 and d["colonias"] == 10 and d["periodos"] == 2
    assert d["robos_promedio_ciudad"] == 8.5  # (16 + 1) / 2
    assert d["colonias_con_robo_promedio"] == 5.5  # (10 + 1) / 2
    assert d["pct_filas_cero"] == 45.0  # 9 de 20
    assert d["positivos_promedio_por_periodo"] == 1.5  # (2 + 1) / 2
    assert d["tasa_positivos"] == 15.0  # 3 de 20
    assert d["tasa_positivos_por_anio"] == {2025: 20.0, 2026: 10.0}
    assert d["periodos_con_corte_aplicado"] == 1  # solo en el primero el corte es >= 2: deja fuera a colonias con robo
    assert d["pct_periodos_con_corte_aplicado"] == 50.0
    assert d["corte_maximo"] == 3
    assert d["corte_aplicado_por_anio"] == {2025: {"aplicados": 1, "periodos": 1}, 2026: {"aplicados": 0, "periodos": 1}}


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_periodo_sin_robos_cuenta_como_corte_no_aplicado(granularidad: str) -> None:
    d = dispersion(panel_de({"2026-01-05": [0, 0, 0], "2026-01-12": [0, 1, 5]}), granularidad)
    assert d["periodos"] == 2 and d["periodos_con_corte_aplicado"] == (1 if granularidad == "semana" else 0)
