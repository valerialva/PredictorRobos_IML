"""Variables de cada colonia-periodo con datos anteriores al periodo predicho (D3).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
"""
import pandas as pd

from . import config


def columnas_variables(granularidad: str) -> list[str]:
    g = config.validar_granularidad(granularidad)
    calendario = ["dia_semana", "mes"] if g == "dia" else ["semana_iso", "mes"]
    ventanas = config.VENTANAS[g]
    return (["robos_ult1", "top_ult1", "media_historica"] + [f"media_{w}" for w in ventanas]
            + [f"top_{w}" for w in ventanas] + calendario)


def construir_variables(panel: pd.DataFrame, granularidad: str) -> pd.DataFrame:
    """Una fila por colonia-periodo con `id_colonia`, `periodo`, `robos`, `etiqueta` y las variables.

    `panel` trae `etiqueta` (etiqueta.etiquetar) y la malla completa de periodos por colonia.
    Todo lo que viene del pasado se desplaza un periodo antes de promediar, así que la fila de un
    periodo nunca ve su propio conteo ni el de periodos posteriores. El calendario sí es del
    periodo predicho: se conoce de antemano.
    """
    g = config.validar_granularidad(granularidad)
    p = panel.sort_values(["id_colonia", "periodo"]).reset_index(drop=True)
    colonia = p["id_colonia"]
    previo = {nombre: p.groupby("id_colonia")[nombre].shift(1) for nombre in ("robos", "etiqueta")}

    salida = p[["id_colonia", "periodo", "robos", "etiqueta"]].copy()
    salida["robos_ult1"] = previo["robos"]
    salida["top_ult1"] = previo["etiqueta"]
    salida["media_historica"] = previo["robos"].groupby(colonia).expanding().mean().reset_index(level=0, drop=True)
    for w in config.VENTANAS[g]:
        for prefijo, nombre in (("media", "robos"), ("top", "etiqueta")):
            salida[f"{prefijo}_{w}"] = previo[nombre].groupby(colonia).rolling(w, min_periods=1).mean().reset_index(level=0, drop=True)
    if g == "dia":
        salida["dia_semana"] = p["periodo"].dt.weekday
    else:
        salida["semana_iso"] = p["periodo"].dt.isocalendar().week.astype("int64")
    salida["mes"] = p["periodo"].dt.month

    historia = [c for c in columnas_variables(g) if c not in ("dia_semana", "semana_iso", "mes")]
    salida[historia] = salida[historia].fillna(0.0)  # sin historia todavía: 0
    return salida
