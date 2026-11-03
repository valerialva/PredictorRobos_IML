import pandas as pd
import pytest

from pipeline import config
from pipeline.baseline import agregar_baseline, puntuar_baseline
from pipeline.variables import construir_variables


def panel_conteos(robos: list[int], granularidad: str, colonia: int = 1) -> pd.DataFrame:
    paso = "D" if granularidad == "dia" else "7D"  # 2026-01-05 es lunes
    return pd.DataFrame({"id_colonia": colonia, "periodo": pd.date_range("2026-01-05", periods=len(robos), freq=paso), "robos": robos})


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_baseline_es_la_media_de_los_periodos_previos_y_cero_sin_historia(granularidad: str) -> None:
    assert puntuar_baseline(panel_conteos([2, 4, 6], granularidad), granularidad).tolist() == [0, 2, 3]


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_baseline_usa_la_ventana_configurada_y_termina_en_el_periodo_anterior(granularidad: str) -> None:
    w = config.VENTANA_BASELINE[granularidad]
    robos = [0] * w + [w, 0]  # un solo conteo de w robos en la posición w
    b = puntuar_baseline(panel_conteos(robos, granularidad), granularidad).tolist()
    assert b[w] == 0  # el periodo del conteo no se ve a sí mismo
    assert b[w + 1] == 1  # w robos entre w periodos previos


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_baseline_no_mezcla_colonias_y_se_une_a_las_variables(granularidad: str) -> None:
    panel = pd.concat([panel_conteos([5] * 6, granularidad, 1), panel_conteos([0] * 6, granularidad, 2)])
    v = agregar_baseline(construir_variables(panel, granularidad), panel, granularidad)
    assert v[v["id_colonia"] == 1]["baseline"].tolist() == [0] + [5] * 5
    assert v[v["id_colonia"] == 2]["baseline"].tolist() == [0] * 6
