"""Variables de cada colonia-periodo con datos de periodos anteriores al periodo predicho (D3, D18).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES). Definiciones en docs/ml/variables.md.
"""
import pandas as pd

from . import calendario, config, vecindad


def columnas_variables(granularidad: str, con_pasos: bool = False, ampliadas: bool = False) -> list[str]:
    """Las variables de D18; con `ampliadas`, también las de calendario y vecindad (D26); con `con_pasos` (modelos por grupo de horizonte), `pasos` al final."""
    g = config.validar_granularidad(granularidad)
    calendario_d18 = ["dia_semana", "mes", "dia_mes"] if g == "dia" else ["semana_iso", "mes"]
    base = calendario_d18 + [f"rezago_{k}" for k in config.REZAGOS[g]] + [f"suma_{w}" for w in config.VENTANAS[g]]
    if ampliadas:
        base += calendario.columnas(g) + vecindad.columnas(g)
    return base + (["pasos"] if con_pasos else [])


def construir_variables(panel: pd.DataFrame, granularidad: str, pasos: int = 1) -> pd.DataFrame:
    """Una fila por colonia-periodo con `id_colonia`, `periodo`, `robos`, `etiqueta` (si el panel la trae) y las variables.

    Solo usa el conteo total de la colonia, desplazado: el rezago k es el conteo k periodos atrás y la
    suma de w periodos termina en el periodo anterior, así que la fila de un periodo nunca ve su propio
    conteo ni el de periodos posteriores. El calendario sale de la fecha del periodo, que se conoce de
    antemano. Donde no hay historia suficiente queda `NaN` (no 0): ver `descartar_sin_historia`.

    `pasos` = h (SC-008): el origen es el periodo t-h, así que todo se desplaza h-1 periodos más: el rezago k es el conteo
    k-1 periodos antes del origen y la suma de w termina en el origen. Con h=1 es lo de siempre.
    """
    g = config.validar_granularidad(granularidad)
    p = panel.sort_values(["id_colonia", "periodo"]).reset_index(drop=True)
    robos = p.groupby("id_colonia")["robos"]
    previo = robos.shift(pasos)
    salida = p[[c for c in ("id_colonia", "periodo", "robos", "etiqueta") if c in p]].copy()
    if g == "dia":
        salida["dia_semana"] = p["periodo"].dt.weekday
        salida["mes"] = p["periodo"].dt.month
        salida["dia_mes"] = p["periodo"].dt.day
    else:
        salida["semana_iso"] = p["periodo"].dt.isocalendar().week.astype("int64")
        salida["mes"] = p["periodo"].dt.month  # el mes del lunes de la semana
    for k in config.REZAGOS[g]:
        salida[f"rezago_{k}"] = robos.shift(k + pasos - 1)
    for w in config.VENTANAS[g]:
        salida[f"suma_{w}"] = previo.groupby(p["id_colonia"]).rolling(w, min_periods=w).sum().reset_index(level=0, drop=True)
    return salida


def descartar_sin_historia(variables: pd.DataFrame, granularidad: str) -> tuple[pd.DataFrame, int]:
    """Quita las filas con alguna variable sin valor (los primeros periodos de cada colonia) y dice cuántas quitó."""
    completa = variables[columnas_variables(granularidad)].notna().all(axis=1)
    return variables[completa].reset_index(drop=True), int((~completa).sum())
