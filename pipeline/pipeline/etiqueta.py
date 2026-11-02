"""Etiqueta: 1 si la colonia está en el 20 % superior del periodo y tiene al menos 1 robo (D4).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
"""
import pandas as pd

from . import config


def etiquetar(panel: pd.DataFrame, granularidad: str, percentil: int = config.UMBRAL_PERCENTIL) -> pd.DataFrame:
    """Agrega `etiqueta` al panel. El corte es el percentil de los conteos del periodo sobre todo el universo.

    Con `higher` el corte es un conteo real y los empates con él quedan dentro. Si el percentil es 0
    (periodos con pocos robos), manda la condición de al menos 1 robo.
    """
    config.validar_granularidad(granularidad)
    corte = panel.groupby("periodo")["robos"].transform(lambda s: s.quantile(percentil / 100, interpolation="higher"))
    salida = panel.copy()
    salida["etiqueta"] = ((panel["robos"] >= corte) & (panel["robos"] >= 1)).astype("int8")
    return salida
