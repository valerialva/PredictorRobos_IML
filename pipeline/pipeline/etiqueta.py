"""Etiqueta: 1 si la colonia está en el 20 % superior del periodo entre las colonias con al menos 1 robo (D16).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
"""
import pandas as pd

from . import config


def cortes(panel: pd.DataFrame, percentil: int = config.UMBRAL_PERCENTIL) -> pd.Series:
    """Corte de cada periodo: el percentil de los conteos entre las colonias con al menos 1 robo.

    Los periodos sin ningún robo no tienen corte. Con `higher` el corte es un conteo real y los empates
    con él quedan dentro de la etiqueta. Sobre todo el universo el percentil 80 sería siempre 0: más
    del 80 % de las colonias no tiene robos en un periodo (docs/ml/diagnostico_dispersion.md).
    """
    return panel[panel["robos"] > 0].groupby("periodo")["robos"].quantile(percentil / 100, interpolation="higher")


def etiquetar(panel: pd.DataFrame, granularidad: str, percentil: int = config.UMBRAL_PERCENTIL) -> pd.DataFrame:
    """Agrega `etiqueta` al panel: 1 si la colonia alcanza el corte de `cortes` (lo que ya exige al menos 1 robo).

    La regla es la misma para `dia` y `semana`: el periodo del panel ya es el día o la semana.
    """
    config.validar_granularidad(granularidad)
    salida = panel.copy()
    salida["etiqueta"] = (panel["robos"] >= panel["periodo"].map(cortes(panel, percentil))).astype("int8")
    return salida
