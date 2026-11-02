"""Construye el panel colonia-periodo desde v_accidentes_activos (D2, D5, D8).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
Uso: docker compose run --rm pipeline python -m pipeline.panel --granularidad dia
"""
import argparse
import hashlib
import json

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from .config import GRANULARIDADES, validar_granularidad
from .db import crear_engine

CONSULTA = """
    SELECT fecha_hecho, id_colonia, estado_colonia, id_tipo_robo, forma_accion
    FROM v_accidentes_activos
"""


def leer_vista(engine: Engine) -> pd.DataFrame:
    with engine.connect() as conexion:
        return pd.read_sql(text(CONSULTA), conexion, parse_dates=["fecha_hecho"])


def periodo_de(fechas: pd.Series, granularidad: str) -> pd.Series:
    """Inicio del periodo de cada fecha: el mismo día, o el lunes de su semana ISO."""
    dias = fechas.dt.normalize()
    if validar_granularidad(granularidad) == "dia":
        return dias
    return dias - pd.to_timedelta(dias.dt.weekday, unit="D")


def construir_panel(registros: pd.DataFrame, granularidad: str) -> tuple[pd.DataFrame, dict]:
    """Panel completo colonia x periodo (con ceros) y reporte de lo que quedó fuera.

    Solo entran registros VALIDADA (D5). El universo son las colonias con al menos un registro (D8).
    Se descartan los periodos que terminan después de la fecha más reciente: una semana a medias
    parecería un periodo tranquilo.
    """
    g = validar_granularidad(granularidad)
    paso = 1 if g == "dia" else 7
    es_valido = registros["estado_colonia"] == "VALIDADA"
    validos = registros[es_valido].copy()
    if validos.empty:
        raise ValueError("no hay registros VALIDADA para construir el panel")
    validos["id_colonia"] = validos["id_colonia"].astype("int64")
    validos["periodo"] = periodo_de(validos["fecha_hecho"], g)

    corte = validos["fecha_hecho"].max().normalize()
    ultimo_inicio = corte - pd.to_timedelta(paso - 1, unit="D")  # último periodo completo
    periodos = pd.date_range(validos["periodo"].min(), ultimo_inicio, freq=f"{paso}D")
    colonias = sorted(validos["id_colonia"].unique())
    malla = pd.MultiIndex.from_product([colonias, periodos], names=["id_colonia", "periodo"])
    conteo = validos.groupby(["id_colonia", "periodo"]).size()
    panel = conteo.reindex(malla, fill_value=0).rename("robos").reset_index()

    reporte = {
        "granularidad": g,
        "registros_leidos": len(registros),
        "excluidos_sin_colonia": int((~es_valido).sum()),
        "excluidos_por_estado": registros.loc[~es_valido, "estado_colonia"].value_counts().to_dict(),
        "registros_en_periodo_incompleto": int((validos["periodo"] > ultimo_inicio).sum()),
        "registros_en_panel": int(panel["robos"].sum()),
        "colonias": len(colonias),
        "periodos": len(periodos),
        "corte": str(corte.date()),
    }
    return panel, reporte


def hash_panel(panel: pd.DataFrame) -> str:
    """SHA-256 del contenido del panel: identifica el dataset de una corrida."""
    return hashlib.sha256(pd.util.hash_pandas_object(panel, index=False).to_numpy().tobytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--granularidad", choices=GRANULARIDADES, required=True)
    panel, reporte = construir_panel(leer_vista(crear_engine()), parser.parse_args().granularidad)
    reporte["hash_dataset"] = hash_panel(panel)
    print(json.dumps(reporte, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
