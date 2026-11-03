"""Variables de calendario (SC-008, D26): salen de la fecha del periodo predicho, que se conoce de antemano, así que no usan ningún conteo.

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES). Festivos de México (Ley Federal del Trabajo): 1 de enero, primer lunes de
febrero, tercer lunes de marzo, 1 de mayo, 16 de septiembre, tercer lunes de noviembre y 25 de diciembre.
"""
import pandas as pd

from . import config

COLUMNAS = {"dia": ["fin_de_semana", "quincena", "festivo", "vispera_festivo", "semana_del_mes"],
            "semana": ["festivos_en_semana", "quincenas_en_semana", "semana_del_mes"]}


def columnas(granularidad: str) -> list[str]:
    return COLUMNAS[config.validar_granularidad(granularidad)]


def festivos(anio: int) -> set[pd.Timestamp]:
    def lunes(mes: int, n: int) -> pd.Timestamp:  # el n-ésimo lunes del mes
        primero = pd.Timestamp(anio, mes, 1)
        return primero + pd.offsets.Day((7 - primero.weekday()) % 7 + 7 * (n - 1))
    return {pd.Timestamp(anio, 1, 1), lunes(2, 1), lunes(3, 3), pd.Timestamp(anio, 5, 1), pd.Timestamp(anio, 9, 16), lunes(11, 3), pd.Timestamp(anio, 12, 25)}


def _es_quincena(dias: pd.Series) -> pd.Series:
    """El día 15 y el último día del mes (días de pago)."""
    return (dias.dt.day == 15) | dias.dt.is_month_end


def agregar_calendario(variables: pd.DataFrame, granularidad: str) -> pd.DataFrame:
    """Agrega las columnas de `columnas(granularidad)` a las variables, calculadas de `periodo` (el día, o el lunes de la semana)."""
    g = config.validar_granularidad(granularidad)
    periodo = variables["periodo"]
    anios = range(int(periodo.dt.year.min()) - 1, int(periodo.dt.year.max()) + 2)
    lista = pd.DatetimeIndex(sorted(f for a in anios for f in festivos(a)))
    salida = variables.copy()
    if g == "dia":
        salida["fin_de_semana"] = (periodo.dt.weekday >= 5).astype("int64")
        salida["quincena"] = _es_quincena(periodo).astype("int64")
        salida["festivo"] = periodo.isin(lista).astype("int64")
        salida["vispera_festivo"] = (periodo + pd.offsets.Day(1)).isin(lista).astype("int64")
    else:
        dias = [periodo + pd.offsets.Day(i) for i in range(7)]
        salida["festivos_en_semana"] = sum(d.isin(lista).astype("int64") for d in dias)
        salida["quincenas_en_semana"] = sum(_es_quincena(d).astype("int64") for d in dias)
    salida["semana_del_mes"] = ((periodo.dt.day - 1) // 7 + 1).astype("int64")
    return salida
