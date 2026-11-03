"""Modelos directos por grupo de horizonte (SC-008, D25): grupos de pasos y variables apiladas.

`pasos` = h: periodos entre el último dato (el origen) y el periodo predicho. Un grupo agrupa varios h con un solo modelo.
Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
"""
from collections.abc import Iterable

import pandas as pd

from . import baseline as bl
from . import config
from .variables import construir_variables


def grupo_de(granularidad: str, pasos: int) -> tuple[int, int]:
    """El grupo (primer h, último h) al que pertenece `pasos`; ValueError si pasa del horizonte máximo."""
    for a, b in config.GRUPOS_HORIZONTE[config.validar_granularidad(granularidad)]:
        if a <= pasos <= b:
            return (a, b)
    raise ValueError(f"pasos {pasos} fuera del horizonte de {granularidad}: de 1 a {config.GRUPOS_HORIZONTE[granularidad][-1][1]}")


def pasos_muestra(grupo: tuple[int, int]) -> list[int]:
    """Pasos con que se entrena y evalúa el grupo: mínimo, medio y máximo (`config.PASOS_MUESTRA`); determinista."""
    a, b = grupo
    return sorted({a, (a + b) // 2, b})[:config.PASOS_MUESTRA]


def variables_por_pasos(panel: pd.DataFrame, granularidad: str, pasos: Iterable[int]) -> pd.DataFrame:
    """Una fila por colonia, periodo y paso: las variables y los baselines con origen t-h, más la columna `pasos`."""
    g = config.validar_granularidad(granularidad)
    partes = [bl.agregar_baselines(construir_variables(panel, g, h), panel, g, h).assign(pasos=h) for h in pasos]
    return pd.concat(partes, ignore_index=True)
