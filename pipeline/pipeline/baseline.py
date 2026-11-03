"""Baseline: media móvil de los últimos periodos (config.VENTANA_BASELINE); el ranking sale de ordenar por ella.

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
"""
import pandas as pd

from . import config


def puntuar_baseline(panel: pd.DataFrame, granularidad: str) -> pd.Series:
    """Media de los conteos de la colonia en hasta VENTANA_BASELINE periodos que terminan en el periodo anterior.

    Sin historia vale 0. Índice: (id_colonia, periodo). Se calcula del panel y no de las variables: la
    ventana (28 días / 4 semanas) no es una de ellas.
    """
    ventana = config.VENTANA_BASELINE[config.validar_granularidad(granularidad)]
    p = panel.sort_values(["id_colonia", "periodo"]).reset_index(drop=True)
    previo = p.groupby("id_colonia")["robos"].shift(1)
    media = previo.groupby(p["id_colonia"]).rolling(ventana, min_periods=1).mean().reset_index(level=0, drop=True)
    return media.fillna(0.0).set_axis(pd.MultiIndex.from_frame(p[["id_colonia", "periodo"]])).rename("baseline")


def agregar_baseline(variables: pd.DataFrame, panel: pd.DataFrame, granularidad: str) -> pd.DataFrame:
    """Agrega la columna `baseline` a las variables, unida por (id_colonia, periodo)."""
    return variables.join(puntuar_baseline(panel, granularidad), on=["id_colonia", "periodo"])
