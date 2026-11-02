import os
from pathlib import Path
from typing import Literal

Granularidad = Literal["dia", "semana"]  # semana = semana ISO, de lunes a domingo
GRANULARIDADES: tuple[Granularidad, ...] = ("dia", "semana")

DATABASE_URL = os.environ.get("DATABASE_URL", "")  # rol pipeline_ml: ver migración 0004
ARTEFACTOS = Path(os.environ.get("ARTEFACTOS_DIR", "/app/artefactos"))
REPORTES = Path(os.environ.get("REPORTES_DIR", "/app/docs/ml"))
SEMILLA = 42  # toda corrida fija la semilla (CLAUDE.md, reglas del pipeline)
UMBRAL_PERCENTIL = 80  # etiqueta: 20 % superior del periodo (docs/ml/decisiones.md, D4)
VENTANAS = {"dia": (7, 28, 91), "semana": (4, 12, 26)}  # periodos hacia atrás de las medias móviles
VENTANA_BASELINE = {"dia": 28, "semana": 4}  # el baseline es la media móvil de esa ventana (D6)


def validar_granularidad(valor: str) -> Granularidad:
    """Todos los módulos reciben `granularidad`; solo se aceptan los valores de GRANULARIDADES."""
    if valor not in GRANULARIDADES:
        raise ValueError(f"granularidad inválida: {valor!r}; usa una de {GRANULARIDADES}")
    return valor  # type: ignore[return-value]
