import pandas as pd
import pytest

from pipeline import config
from pipeline.etiqueta import etiquetar


def panel_de(robos: list[int]) -> pd.DataFrame:
    return pd.DataFrame({"id_colonia": range(len(robos)), "periodo": pd.Timestamp("2026-01-05"), "robos": robos})


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_20_por_ciento_superior(granularidad: str) -> None:
    salida = etiquetar(panel_de([0, 0, 0, 0, 0, 0, 0, 0, 3, 5]), granularidad)
    assert salida["etiqueta"].tolist() == [0] * 8 + [1, 1]


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_exige_al_menos_un_robo(granularidad: str) -> None:
    salida = etiquetar(panel_de([0] * 9 + [1]), granularidad)  # el percentil 80 es 0: no basta con empatar
    assert salida["etiqueta"].tolist() == [0] * 9 + [1]
    assert etiquetar(panel_de([0] * 10), granularidad)["etiqueta"].sum() == 0


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_el_corte_es_por_periodo(granularidad: str) -> None:
    panel = pd.concat([panel_de([0] * 8 + [3, 5]), panel_de([0] * 8 + [50, 90]).assign(periodo=pd.Timestamp("2026-01-12"))])
    salida = etiquetar(panel.reset_index(drop=True), granularidad)
    assert salida.groupby("periodo")["etiqueta"].sum().tolist() == [2, 2]


def test_granularidad_invalida() -> None:
    with pytest.raises(ValueError):
        etiquetar(panel_de([1, 2]), "mes")
