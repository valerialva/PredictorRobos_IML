"""Etiqueta. `semana`: 1 si la colonia está en el 20 % superior entre las colonias con al menos 1 robo (D16).
`dia`: 1 si la colonia tuvo al menos 1 robo (D17).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
"""
import pandas as pd

from . import config


def cortes(panel: pd.DataFrame, granularidad: str, percentil: int = config.UMBRAL_PERCENTIL) -> pd.Series:
    """Corte de cada periodo con robos (los periodos sin ningún robo no tienen corte).

    `semana`: el percentil de los conteos entre las colonias con al menos 1 robo. Con `higher` el corte es
    un conteo real y los empates con él quedan dentro. `dia`: 1, basta con haber tenido un robo; en un día
    casi todas las colonias con robo tienen exactamente 1 y el percentil no distingue a nadie (D17).
    """
    con_robo = panel[panel["robos"] > 0]
    if config.validar_granularidad(granularidad) == "dia":
        return pd.Series(1, index=pd.Index(sorted(con_robo["periodo"].unique()), name="periodo"))
    return con_robo.groupby("periodo")["robos"].quantile(percentil / 100, interpolation="higher")


def etiquetar(panel: pd.DataFrame, granularidad: str, percentil: int = config.UMBRAL_PERCENTIL) -> pd.DataFrame:
    """Agrega `etiqueta` al panel: 1 si la colonia alcanza el corte de `cortes` (lo que ya exige al menos 1 robo)."""
    salida = panel.copy()
    salida["etiqueta"] = (panel["robos"] >= panel["periodo"].map(cortes(panel, granularidad, percentil))).astype("int8")
    return salida
