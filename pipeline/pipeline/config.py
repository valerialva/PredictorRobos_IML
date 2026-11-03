import os
from pathlib import Path
from typing import Literal

Granularidad = Literal["dia", "semana"]  # semana = semana ISO, de lunes a domingo
GRANULARIDADES: tuple[Granularidad, ...] = ("dia", "semana")

DATABASE_URL = os.environ.get("DATABASE_URL", "")  # rol pipeline_ml: ver migración 0004
ARTEFACTOS = Path(os.environ.get("ARTEFACTOS_DIR", "/app/artefactos"))
REPORTES = Path(os.environ.get("REPORTES_DIR", "/app/docs/ml"))
SEMILLA = 42  # toda corrida fija la semilla (CLAUDE.md, reglas del pipeline)
FRACCION_MES_MINIMO = 0.25  # corte automático: ignora meses finales con menos de esta fracción de la mediana mensual
UMBRAL_PERCENTIL = 80  # etiqueta: 20 % superior del periodo (docs/ml/decisiones.md, D4)
REZAGOS = {"dia": (1, 7, 14, 28), "semana": (1, 2, 4)}  # periodos hacia atrás del conteo de la colonia (D18)
VENTANAS = {"dia": (7, 14), "semana": (2, 4)}  # sumas móviles que terminan en el periodo anterior (D18)
VENTANA_BASELINE = {"dia": 28, "semana": 4}  # el baseline es la media móvil de esa ventana (D6)
K_EVALUACION = 20  # colonias del ranking que se evalúan (D11)
N_VENTANAS = 3  # ventanas de validación temporal consecutivas (D12)
PERIODOS_VENTANA = {"dia": 90, "semana": 13}  # largo de cada ventana de prueba
VENTANAS_A_GANAR = 2  # el candidato debe ganar al baseline en al menos 2 de N_VENTANAS (D12)


def validar_granularidad(valor: str) -> Granularidad:
    """Todos los módulos reciben `granularidad`; solo se aceptan los valores de GRANULARIDADES."""
    if valor not in GRANULARIDADES:
        raise ValueError(f"granularidad inválida: {valor!r}; usa una de {GRANULARIDADES}")
    return valor  # type: ignore[return-value]
