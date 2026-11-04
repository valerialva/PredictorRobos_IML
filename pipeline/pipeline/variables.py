"""Variables de cada colonia-periodo con datos de periodos anteriores al periodo predicho (D3, D18).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES). Definiciones en docs/ml/variables.md.
"""
import numpy as np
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


def columnas_largas(granularidad: str) -> list[str]:
    """Variables de memoria larga (D30), después de las de D18 y las ampliadas. Solo las usan los modelos (`modelos.columnas_modelo`)."""
    g = config.validar_granularidad(granularidad)
    return ([f"media_{w}" for w in config.VENTANAS_LARGAS[g]] + [f"ewm_{h}" for h in config.VIDAS_MEDIAS[g]]
            + ["tasa_exp", "desde_ultimo", "ratio_corto_largo"] + (["mismo_dia_8"] if g == "dia" else []))


def variables_largas(panel: pd.DataFrame, granularidad: str, pasos: int = 1) -> pd.DataFrame:
    """Memoria larga por (periodo, id_colonia) con origen t-`pasos`. TODAS parten del conteo desplazado `pasos` periodos: la fila de D nunca ve
    D ni lo posterior (con pasos=h, tampoco lo que ocurre entre el origen y D). El mismo día de la semana se desplaza h-1 más, como los rezagos."""
    g = config.validar_granularidad(granularidad)
    ancho = panel.pivot(index="periodo", columns="id_colonia", values="robos").sort_index().astype(float)
    prev, minp = ancho.shift(pasos), config.MIN_HISTORIA[g]
    cols: dict[str, pd.DataFrame] = {f"media_{w}": prev.rolling(w, min_periods=min(w, minp)).mean() for w in config.VENTANAS_LARGAS[g]}
    for h in config.VIDAS_MEDIAS[g]:
        cols[f"ewm_{h}"] = prev.ewm(halflife=h, adjust=False, min_periods=minp).mean()
    cols["tasa_exp"] = prev.expanding(min_periods=minp).mean()
    pos = np.arange(len(ancho))[:, None] * np.ones((1, ancho.shape[1]))
    ultimo = pd.DataFrame(np.where(prev.to_numpy() > 0, pos, np.nan), index=ancho.index, columns=ancho.columns).ffill()
    tope = 365 if g == "dia" else 52
    cols["desde_ultimo"] = pd.DataFrame(pos - ultimo.to_numpy(), index=ancho.index, columns=ancho.columns).clip(upper=tope).fillna(tope)
    if g == "dia":
        desplazados = [ancho.shift(pasos - 1 + 7 * k) for k in range(1, 9)]  # promedio de los que existen (los modelos lineales no admiten NaN)
        cuenta = sum(d.notna().astype(float) for d in desplazados)
        cols["mismo_dia_8"] = (sum(d.fillna(0) for d in desplazados) / cuenta).where(cuenta > 0)
    cols["ratio_corto_largo"] = cols[f"ewm_{config.VIDAS_MEDIAS[g][0]}"] / (cols[f"ewm_{config.VIDAS_MEDIAS[g][-1]}"] + 1e-3)
    largo = pd.concat({n: d.stack(future_stack=True) for n, d in cols.items()}, axis=1)
    largo.index.names = ["periodo", "id_colonia"]
    return largo.reset_index()[["periodo", "id_colonia", *columnas_largas(g)]]


def agregar_largas(variables: pd.DataFrame, panel: pd.DataFrame, granularidad: str, pasos: int = 1) -> pd.DataFrame:
    """Agrega las variables de memoria larga a las variables, unidas por (periodo, id_colonia); conserva el orden de las filas."""
    return variables.merge(variables_largas(panel, granularidad, pasos), on=["periodo", "id_colonia"], how="left")
