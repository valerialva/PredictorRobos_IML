"""Endpoints SIMULADOS de riesgo: ranking fijo, sin BD ni modelo. Se reemplazarán por lecturas de
v_ranking_activo / version_modelo cuando exista el módulo de ML por lotes."""
from datetime import date, datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from ..deps import usuario_actual
from ..schemas import Horizonte, ModeloEstadoSalida, PrediccionesSalida, PrediccionSimulada, VariableInfluyente

router = APIRouter(tags=["Simulado"], dependencies=[Depends(usuario_actual)])

AVISO = ("SIMULADO: datos fijos de ejemplo, no provienen de un modelo entrenado. "
         "El índice es prioridad relativa, no probabilidad; hay subregistro de robos.")
MODELO, VERSION, DATASET = "BASELINE_PROMEDIO", "simulado-0.1", "simulado-2026-10"
TOP_K = 5

# (id_colonia, colonia, score) de mayor a menor; ids según el orden del seed
_RANKING = [
    (1, "Centro Histórico", 82.4), (2, "San Miguel", 74.1), (4, "Las Joyas", 68.9), (3, "El Coecillo", 61.3),
    (5, "10 de Mayo", 54.2), (8, "Piletas", 41.7), (7, "Campestre", 27.5), (10, "Jardines de Jerez", 18.9),
]
_VARIABLES = [
    VariableInfluyente(variable="robos_ultimos_30_dias", peso=0.41),
    VariableInfluyente(variable="promedio_historico_mes", peso=0.33),
    VariableInfluyente(variable="proporcion_con_violencia", peso=0.26),
]


def _nivel(score: float) -> str:
    if score < 30:
        return "BAJO"
    return "MODERADO" if score <= 55 else "ALTO" if score <= 70 else "MUY_ALTO"


@router.get("/predicciones", response_model=PrediccionesSalida, summary="Ranking de riesgo (SIMULADO)")
def predicciones(
    fecha_objetivo: Annotated[date | None, Query(description="Por defecto, hoy")] = None,
    horizonte: Horizonte = "SEMANA",
) -> PrediccionesSalida:
    """**SIMULADO.** Devuelve siempre el mismo ranking, con la estructura de `prediccion_riesgo`."""
    fecha = fecha_objetivo or date.today()
    filas = [
        PrediccionSimulada(
            id_colonia=i, colonia=nombre, fecha_objetivo=fecha, horizonte=horizonte, score_riesgo=score,
            nivel_prioridad=_nivel(score), posicion_ranking=pos, en_top_k=pos <= TOP_K,
            variables_influyentes=_VARIABLES, modelo=MODELO, version_modelo=VERSION, version_dataset=DATASET,
        )
        for pos, (i, nombre, score) in enumerate(_RANKING, start=1)
    ]
    return PrediccionesSalida(aviso=AVISO, fecha_objetivo=fecha, horizonte=horizonte, predicciones=filas)


@router.get("/modelo/estado", response_model=ModeloEstadoSalida, summary="Estado del modelo (SIMULADO)")
def modelo_estado() -> ModeloEstadoSalida:
    """**SIMULADO.** `desactualizado` es fijo; lo real se calculará comparando cambios de datos vs `entrenado_en`."""
    return ModeloEstadoSalida(
        aviso=AVISO, modelo=MODELO, version_modelo=VERSION, version_dataset=DATASET,
        entrenado_en=datetime(2026, 10, 1, tzinfo=timezone.utc), desactualizado=False,
    )
