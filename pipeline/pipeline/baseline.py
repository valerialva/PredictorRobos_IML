"""Baselines: media móvil de 28 días (4 semanas), promedio del mismo día de la semana en las últimas 8 semanas y
orden aleatorio con semilla fija (D19, docs/ml/protocolo_validacion.md).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES). Cada función devuelve una Serie con índice
(id_colonia, periodo); ninguna usa datos del periodo ni posteriores.
"""
import numpy as np
import pandas as pd

from . import config

SEMANAS_MISMO_DIA = 8


def _ordenado(panel: pd.DataFrame) -> pd.DataFrame:
    return panel.sort_values(["id_colonia", "periodo"]).reset_index(drop=True)


def _con_indice(valores: pd.Series, p: pd.DataFrame, nombre: str) -> pd.Series:
    return valores.set_axis(pd.MultiIndex.from_frame(p[["id_colonia", "periodo"]])).rename(nombre)


def media_movil(panel: pd.DataFrame, granularidad: str, ventana: int | None = None, pasos: int = 1) -> pd.Series:
    """Media de los conteos de la colonia en hasta `ventana` (por defecto VENTANA_BASELINE) periodos que terminan en el origen t-`pasos` (el periodo anterior con `pasos`=1).

    Sin historia vale 0. Se calcula del panel y no de las variables: la ventana (28 días / 4 semanas) no es una de ellas.
    """
    por_defecto = config.VENTANA_BASELINE[config.validar_granularidad(granularidad)]
    ventana = ventana or por_defecto
    p = _ordenado(panel)
    previo = p.groupby("id_colonia")["robos"].shift(pasos)
    media = previo.groupby(p["id_colonia"]).rolling(ventana, min_periods=1).mean().reset_index(level=0, drop=True)
    return _con_indice(media.fillna(0.0), p, "baseline_media_movil" if ventana == por_defecto else f"baseline_media_movil_{ventana}")


def mismo_dia_semana(panel: pd.DataFrame, granularidad: str, pasos: int = 1) -> pd.Series:
    """Media de los conteos de la colonia en D-7, D-14, ..., D-56 (hasta los disponibles; 0 sin historia). Solo `dia`.
    Con `pasos` = h empieza en el primer múltiplo de 7 que no pasa del origen D-h."""
    if config.validar_granularidad(granularidad) != "dia":
        raise ValueError("el promedio del mismo día de la semana solo existe con granularidad dia")
    p = _ordenado(panel)
    desplazados = pd.concat([p.groupby("id_colonia")["robos"].shift(7 * j) for j in range(-(-pasos // 7), -(-pasos // 7) + SEMANAS_MISMO_DIA)], axis=1)
    media = desplazados.sum(axis=1) / desplazados.notna().sum(axis=1).replace(0, np.nan)
    return _con_indice(media.fillna(0.0), p, "baseline_mismo_dia")


def aleatorio(panel: pd.DataFrame, granularidad: str) -> pd.Series:
    """Un número al azar en [0, 1) por colonia y periodo, con la semilla fija y la fecha del periodo.

    El orden de un periodo no depende de los demás periodos ni de los conteos. También sirve para desempatar
    al mostrar un ranking (`evaluar.ranking`).
    """
    config.validar_granularidad(granularidad)
    p = panel[["id_colonia", "periodo"]].sort_values(["periodo", "id_colonia"]).reset_index(drop=True)
    valores = np.empty(len(p))
    for periodo, filas in p.groupby("periodo").indices.items():
        valores[filas] = np.random.default_rng([config.SEMILLA, pd.Timestamp(periodo).toordinal()]).random(len(filas))
    return _con_indice(pd.Series(valores), p, "baseline_aleatorio")


def agregar_baselines(variables: pd.DataFrame, panel: pd.DataFrame, granularidad: str, pasos: int = 1) -> pd.DataFrame:
    """Agrega a las variables una columna `baseline_*` por baseline, unida por (id_colonia, periodo)."""
    g = config.validar_granularidad(granularidad)
    extra = [mismo_dia_semana(panel, g, pasos)] if g == "dia" else [media_movil(panel, g, ventana=8, pasos=pasos)]  # día: mismo día de la semana; semana: 8 semanas
    series = [media_movil(panel, g, pasos=pasos), aleatorio(panel, g), *extra]
    return variables.join(pd.concat(series, axis=1), on=["id_colonia", "periodo"])
