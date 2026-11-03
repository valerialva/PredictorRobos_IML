"""Evaluación con corte temporal: recall@K, precision@K, F1, PR-AUC y supera_baseline (D6, D11, D12).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
Uso: docker compose run --rm pipeline python -m pipeline.evaluar --granularidad dia
"""
import argparse
from collections.abc import Callable

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from . import config
from .baseline import agregar_baseline
from .db import crear_engine
from .etiqueta import etiquetar
from .panel import construir_panel, hash_panel, leer_vista
from .variables import columnas_variables, construir_variables, descartar_sin_historia

# Un candidato recibe (entrenamiento, prueba) y devuelve el puntaje de cada fila de prueba (más alto = más riesgo).
Candidato = Callable[[pd.DataFrame, pd.DataFrame], pd.Series]


def ventanas_temporales(periodos: pd.Series, granularidad: str) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Últimas N_VENTANAS ventanas de prueba consecutivas, de la más antigua a la más reciente."""
    largo = config.PERIODOS_VENTANA[config.validar_granularidad(granularidad)]
    unicos = np.sort(periodos.unique())
    if len(unicos) < config.N_VENTANAS * largo + 1:
        raise ValueError(f"se necesitan más de {config.N_VENTANAS * largo} periodos; hay {len(unicos)}")
    inicio = len(unicos) - config.N_VENTANAS * largo
    return [(pd.Timestamp(unicos[inicio + i * largo]), pd.Timestamp(unicos[inicio + (i + 1) * largo - 1]))
            for i in range(config.N_VENTANAS)]


def metricas(datos: pd.DataFrame, k: int = config.K_EVALUACION) -> dict[str, float]:
    """Métricas de un ranking por periodo. `datos`: periodo, etiqueta y puntaje. Empates: azar con semilla fija."""
    d = datos[["periodo", "etiqueta", "puntaje"]].copy()
    d["desempate"] = np.random.default_rng(config.SEMILLA).random(len(d))
    d = d.sort_values(["periodo", "puntaje", "desempate"], ascending=[True, False, True])
    aciertos = d[d.groupby("periodo").cumcount() < k].groupby("periodo")["etiqueta"].sum()
    positivos = d.groupby("periodo")["etiqueta"].sum()
    con_positivos = positivos > 0
    recall = float((aciertos[con_positivos] / positivos[con_positivos]).mean()) if con_positivos.any() else 0.0
    precision = float((aciertos / k).mean())
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    pr_auc = float(average_precision_score(d["etiqueta"], d["puntaje"])) if d["etiqueta"].any() else 0.0
    return {"recall_at_k": recall, "precision_at_k": precision, "f1_score": f1, "pr_auc": pr_auc}


def evaluar(variables: pd.DataFrame, granularidad: str, candidatos: dict[str, Candidato],
            k: int = config.K_EVALUACION) -> pd.DataFrame:
    """Una fila por candidato y ventana. El entrenamiento de cada ventana es todo lo anterior a su inicio,
    sin las filas a las que les faltan variables (los primeros periodos de cada colonia, D18)."""
    filas = []
    variables_modelo = columnas_variables(granularidad)
    for n, (inicio, fin) in enumerate(ventanas_temporales(variables["periodo"], granularidad), start=1):
        entrenamiento = variables[variables["periodo"] < inicio].dropna(subset=variables_modelo)
        prueba = variables[(variables["periodo"] >= inicio) & (variables["periodo"] <= fin)]
        for nombre, candidato in candidatos.items():
            puntaje = candidato(entrenamiento, prueba)
            filas.append({"modelo": nombre, "ventana": n, "inicio": inicio, "fin": fin,
                          **metricas(prueba.assign(puntaje=puntaje.to_numpy()), k)})
    return pd.DataFrame(filas)


def supera_baseline(resultados: pd.DataFrame, candidato: str, baseline: str = "BASELINE_PROMEDIO") -> bool:
    """D12: gana en recall@K en al menos VENTANAS_A_GANAR ventanas y en el promedio."""
    r = resultados.pivot(index="ventana", columns="modelo", values="recall_at_k")
    return bool((r[candidato] > r[baseline]).sum() >= config.VENTANAS_A_GANAR and r[candidato].mean() > r[baseline].mean())


def candidato_baseline(entrenamiento: pd.DataFrame, prueba: pd.DataFrame) -> pd.Series:
    """El baseline no aprende: su puntaje ya viene en la columna `baseline` (ver baseline.agregar_baseline)."""
    return prueba["baseline"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--granularidad", choices=config.GRANULARIDADES, required=True)
    parser.add_argument("--hasta", help="último día con datos (YYYY-MM-DD); por defecto, el corte automático")
    args = parser.parse_args()
    g = args.granularidad
    panel, reporte = construir_panel(leer_vista(crear_engine()), g, args.hasta)
    etiquetado = etiquetar(panel, g)
    variables, sin_historia = descartar_sin_historia(agregar_baseline(construir_variables(etiquetado, g), etiquetado, g), g)
    resultados = evaluar(variables, g, {"BASELINE_PROMEDIO": candidato_baseline})
    print(f"granularidad={g} k={config.K_EVALUACION} corte={reporte['corte']} hash_dataset={hash_panel(panel)} filas_sin_historia={sin_historia}")
    print(resultados.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
