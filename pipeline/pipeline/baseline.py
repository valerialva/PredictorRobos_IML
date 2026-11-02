"""Baseline: media móvil de los últimos periodos (config.VENTANA_BASELINE); el ranking sale de ordenar por ella.

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
"""
import pandas as pd

from . import config


def puntuar_baseline(variables: pd.DataFrame, granularidad: str) -> pd.Series:
    """Puntaje del baseline por colonia-periodo: ya es una variable (media_<ventana>), calculada sin ver el periodo."""
    return variables[f"media_{config.VENTANA_BASELINE[config.validar_granularidad(granularidad)]}"]
