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
KS = (10, 20, 50)  # colonias del ranking que se evalúan (D19)
ENTRENAMIENTO = ("2020-01-01", "2024-12-31")  # protocolo de validación (D19)
VALIDACION = ("2025-01-01", "2025-12-31")
PRUEBA_INICIO = "2026-01-01"  # la prueba va de aquí al corte de los datos (D23); no se toca hasta la medición final
MESES_A_GANAR = 8  # de los 12 meses de validación, para que un candidato avance (D21)
# Modelos directos (SC-008, D25): un modelo por grupo de pasos h (periodos entre el último dato y el periodo predicho). 70 días = 10 semanas.
GRUPOS_HORIZONTE = {"dia": ((1, 1), (2, 7), (8, 14), (15, 28), (29, 70)), "semana": ((1, 1), (2, 3), (4, 6), (7, 10))}
PASOS_MUESTRA = 2  # pasos de cada grupo con que se entrena y se evalúa (el mínimo y el máximo): apilarlos todos no cabe en memoria (D25)
# Variables de memoria larga (SC-012, D30): medias y promedios exponenciales de periodos anteriores al origen, tasa histórica y recencia.
VENTANAS_LARGAS = {"dia": (28, 56, 91, 182, 365), "semana": (4, 8, 13, 26, 52)}
VIDAS_MEDIAS = {"dia": (7, 28, 91), "semana": (2, 8, 26)}
MIN_HISTORIA = {"dia": 28, "semana": 4}  # periodos mínimos para que una media larga valga (D18 ya descarta las filas sin esa historia)
K_VECINOS = 5  # colonias más cercanas de cada colonia para las variables de vecindad (D26)
K_TOP = 20  # colonias que se marcan `en_top_k` en cada predicción (D11)


def protocolo(corte: str) -> dict[str, tuple[str, str]]:
    """Ventanas del protocolo (D19) con el corte de los datos: solo el final de la prueba se mueve (D23); entrenamiento y validación,
    y con ellos la regla D21, no cambian."""
    if corte <= VALIDACION[1]:
        raise ValueError(f"el corte {corte} cae en la validación o antes: la prueba (desde {PRUEBA_INICIO}) quedaría vacía")
    return {"entrenamiento": ENTRENAMIENTO, "validacion": VALIDACION, "prueba": (PRUEBA_INICIO, corte)}


def validar_granularidad(valor: str) -> Granularidad:
    """Todos los módulos reciben `granularidad`; solo se aceptan los valores de GRANULARIDADES."""
    if valor not in GRANULARIDADES:
        raise ValueError(f"granularidad inválida: {valor!r}; usa una de {GRANULARIDADES}")
    return valor  # type: ignore[return-value]
