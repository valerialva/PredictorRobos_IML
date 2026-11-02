"""Etiqueta: 1 si la colonia está en el 20 % superior del periodo y tiene al menos 1 robo (D4).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
"""
import pandas as pd

from . import config


def cortes(panel: pd.DataFrame, percentil: int = config.UMBRAL_PERCENTIL) -> pd.Series:
    """Corte de cada periodo: el percentil de los conteos sobre todo el universo.

    Con `higher` el corte es un conteo real y los empates con él quedan dentro de la etiqueta.
    """
    return panel.groupby("periodo")["robos"].quantile(percentil / 100, interpolation="higher")


def etiquetar(panel: pd.DataFrame, granularidad: str, percentil: int = config.UMBRAL_PERCENTIL) -> pd.DataFrame:
    """Agrega `etiqueta` al panel: el corte de `cortes` y, además, al menos 1 robo.

    Si el percentil es 0 (periodos con pocos robos), manda la condición de al menos 1 robo.
    La regla es la misma para `dia` y `semana`: el periodo del panel ya es el día o la semana.
    """
    config.validar_granularidad(granularidad)
    corte = panel["periodo"].map(cortes(panel, percentil))
    salida = panel.copy()
    salida["etiqueta"] = ((panel["robos"] >= corte) & (panel["robos"] >= 1)).astype("int8")
    return salida
