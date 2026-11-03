"""Registro de todas las corridas del pipeline (SC-008 L6, tabla `corrida_pipeline`): una fila por corrida, buena o fallida.

Uso en un módulo:
    with corridas.registrar("MODELOS", g, grupo, parametros) as c:
        ...
        c.update(hash_dataset=..., corte=..., resultado={...})

La fila se inserta al terminar (OK) o al fallar (ERROR, y se relanza el error), en una conexión propia que confirma: una corrida que
revierte su transacción de trabajo igual queda anotada. `pipeline_ml` solo inserta y lee: el registro no se reescribe.
"""
import json
import math
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.engine import Connection

from . import config
from .db import crear_engine

MODULOS = ("PANEL", "DIAGNOSTICO", "REPORTE", "EVALUAR", "MODELOS", "PREDECIR")
JSONB = ("parametros", "resultado")
INSERTAR = text("""
    INSERT INTO corrida_pipeline (modulo, granularidad, grupo_horizonte, hash_dataset, hash_algoritmo, semilla, corte, parametros, resultado,
                                  estado, error, iniciada_en)
    VALUES (:modulo, :granularidad, :grupo_horizonte, :hash_dataset, :hash_algoritmo, :semilla, :corte, CAST(:parametros AS jsonb),
            CAST(:resultado AS jsonb), :estado, :error, :iniciada_en)""")


def _json(valor) -> str | None:
    """JSON válido para jsonb: los NaN e infinitos (métricas de periodos sin positivos) pasan a null y los tipos de numpy a los de Python."""
    def limpio(v):
        if isinstance(v, dict):
            return {str(k): limpio(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [limpio(x) for x in v]
        if hasattr(v, "item"):
            return limpio(v.item())
        return None if isinstance(v, float) and not math.isfinite(v) else v
    return None if valor is None else json.dumps(limpio(valor), default=str)


@contextmanager
def registrar(modulo: str, granularidad: str | None = None, grupo: tuple[int, int] | None = None, parametros: dict | None = None,
              conexion: Connection | None = None) -> Iterator[dict]:
    """Devuelve un dict que el módulo llena (`hash_dataset`, `hash_algoritmo`, `corte`, `resultado`; la semilla va por defecto). Con `conexion`
    (pruebas) la fila se escribe ahí; sin ella, en una conexión propia que confirma."""
    if modulo not in MODULOS:
        raise ValueError(f"módulo desconocido: {modulo!r}; usa uno de {MODULOS}")
    datos: dict = {"hash_dataset": None, "hash_algoritmo": None, "corte": None, "resultado": None, "semilla": config.SEMILLA}
    inicio = datetime.now(timezone.utc)
    estado, error = "OK", None
    try:
        yield datos
    except BaseException as e:
        estado, error = "ERROR", f"{type(e).__name__}: {e}"[:2000]
        raise
    finally:
        fila = {"modulo": modulo, "granularidad": None if granularidad is None else config.validar_granularidad(granularidad).upper(),
                "grupo_horizonte": None if grupo is None else f"{grupo[0]}-{grupo[1]}", "estado": estado, "error": error, "iniciada_en": inicio,
                "parametros": _json(parametros),
                "resultado": _json(datos["resultado"]),
                **{k: datos[k] for k in ("hash_dataset", "hash_algoritmo", "semilla", "corte")}}
        if conexion is not None:
            conexion.execute(INSERTAR, fila)
        else:
            with crear_engine().begin() as propia:
                propia.execute(INSERTAR, fila)
