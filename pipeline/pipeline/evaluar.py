"""Protocolo de validación: periodos sin traslape, Recall@K y Precision@K por periodo, F1 con umbral de validación y PR-AUC
(D19, docs/ml/protocolo_validacion.md).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
Los empates de puntaje se miden con el valor esperado del desempate al azar y se muestran con `ranking`.
Uso: docker compose run --rm pipeline python -m pipeline.evaluar --granularidad dia
"""
import argparse
from collections.abc import Callable

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from . import config
from .baseline import agregar_baselines, aleatorio
from .db import crear_engine
from .etiqueta import etiquetar
from .panel import construir_panel, hash_panel, leer_vista
from .variables import columnas_variables, construir_variables, descartar_sin_historia

# Un candidato recibe (entrenamiento, evaluado) y devuelve el puntaje de cada fila evaluada (más alto = más riesgo).
Candidato = Callable[[pd.DataFrame, pd.DataFrame], pd.Series]
CONJUNTOS = {"entrenamiento": config.ENTRENAMIENTO, "validacion": config.VALIDACION, "prueba": config.PRUEBA}


def particion(periodos: pd.Series, granularidad: str) -> pd.Series:
    """Conjunto de cada periodo. Uno pertenece a un conjunto solo si todos sus días caen dentro; el resto es `descartado`."""
    ultimo_dia = pd.to_timedelta(1 if config.validar_granularidad(granularidad) == "dia" else 7, unit="D") - pd.to_timedelta(1, unit="D")
    etiquetas = pd.Series("descartado", index=periodos.index)
    for nombre, (inicio, fin) in CONJUNTOS.items():
        dentro = (periodos >= pd.Timestamp(inicio)) & (periodos + ultimo_dia <= pd.Timestamp(fin))
        etiquetas[dentro] = nombre
    return etiquetas


def metricas_por_periodo(datos: pd.DataFrame, ks: tuple[int, ...] = config.KS) -> pd.DataFrame:
    """Recall@K y Precision@K de cada periodo. `datos`: periodo, etiqueta y puntaje.

    Los empates se miden con el valor esperado de desempatar al azar: si el corte de K cae dentro de un grupo
    de m colonias con p positivas y quedan s lugares, se cuentan s*p/m aciertos. No depende del orden de las
    filas ni de la semilla.
    """
    filas = {}
    for periodo, g in datos.groupby("periodo"):
        puntaje, etiqueta = g["puntaje"].to_numpy(), g["etiqueta"].to_numpy()
        positivos = int(etiqueta.sum())
        fila: dict[str, float] = {"n_positivos": positivos}
        for k in ks:
            corte = np.sort(puntaje)[::-1][min(k, len(g)) - 1]
            arriba = puntaje > corte
            grupo = puntaje == corte
            aciertos = etiqueta[arriba].sum() + (k - arriba.sum()) * etiqueta[grupo].sum() / grupo.sum()
            fila[f"recall_at_{k}"] = aciertos / positivos if positivos else np.nan
            fila[f"precision_at_{k}"] = aciertos / k
        filas[periodo] = fila
    return pd.DataFrame.from_dict(filas, orient="index").rename_axis("periodo")


def _columnas_metricas(por_periodo: pd.DataFrame) -> list[str]:
    return [c for c in por_periodo.columns if c.startswith(("recall_at_", "precision_at_"))]


def resumir(por_periodo: pd.DataFrame) -> dict[str, float]:
    """Promedio por periodo de cada métrica. Los periodos sin positivos no tienen recall y quedan fuera de todo."""
    con_positivos = por_periodo[por_periodo["n_positivos"] > 0]
    resumen = {c: float(con_positivos[c].mean()) for c in _columnas_metricas(por_periodo)}
    return resumen | {"periodos_evaluados": len(con_positivos), "periodos_excluidos_sin_positivos": len(por_periodo) - len(con_positivos)}


def resumir_por_mes(por_periodo: pd.DataFrame) -> pd.DataFrame:
    """Lo mismo que `resumir`, por mes (con semana, el mes del lunes)."""
    mes = por_periodo.index.to_period("M").astype(str)
    con_positivos = por_periodo["n_positivos"] > 0
    medias = por_periodo[con_positivos].groupby(mes[con_positivos])[_columnas_metricas(por_periodo)].mean()
    medias["periodos_evaluados"] = con_positivos.groupby(mes).sum()
    return medias.rename_axis("mes")


def f1_con_umbral(datos: pd.DataFrame, umbral: float) -> float:
    """F1 de todas las filas juntas si se predice positiva a la colonia con puntaje >= umbral."""
    predicho, real = datos["puntaje"] >= umbral, datos["etiqueta"] == 1
    tp, fp, fn = int((predicho & real).sum()), int((predicho & ~real).sum()), int((~predicho & real).sum())
    return 2 * tp / (2 * tp + fp + fn) if tp else 0.0


def elegir_umbral(datos: pd.DataFrame) -> float:
    """Umbral de puntaje que maximiza el F1 de todas las filas juntas (en empate, el más alto).

    Con las filas ordenadas por puntaje, predecir positivas a las primeras `n` da F1 = 2*TP / (n + positivos).
    Solo cuentan los cortes entre puntajes distintos.
    """
    orden = np.argsort(-datos["puntaje"].to_numpy(), kind="stable")
    puntaje, etiqueta = datos["puntaje"].to_numpy()[orden], datos["etiqueta"].to_numpy()[orden]
    fin_de_grupo = np.append(puntaje[1:] != puntaje[:-1], True)  # última fila de cada puntaje distinto
    tp = np.cumsum(etiqueta)[fin_de_grupo]
    predichos = np.arange(1, len(puntaje) + 1)[fin_de_grupo]
    f1 = 2 * tp / (predichos + etiqueta.sum())
    return float(puntaje[fin_de_grupo][int(np.argmax(f1))])  # argmax toma el primero: el umbral más alto


def pr_auc(datos: pd.DataFrame) -> float:
    """PR-AUC (precisión media) de todas las filas juntas. Los puntajes iguales son un solo escalón."""
    return float(average_precision_score(datos["etiqueta"], datos["puntaje"])) if datos["etiqueta"].any() else 0.0


def ranking(datos: pd.DataFrame, granularidad: str) -> pd.DataFrame:
    """Ranking para mostrar: por puntaje descendente y, en empate, al azar con la semilla fija (`baseline.aleatorio`)."""
    azar = aleatorio(datos, granularidad).rename("desempate")
    r = datos.join(azar, on=["id_colonia", "periodo"]).sort_values(["periodo", "puntaje", "desempate"], ascending=[True, False, True])
    r["posicion"] = r.groupby("periodo").cumcount() + 1
    return r.drop(columns="desempate").reset_index(drop=True)


def evaluar(variables: pd.DataFrame, granularidad: str, candidatos: dict[str, Candidato], conjunto: str = "validacion") -> dict[str, dict]:
    """Evalúa cada candidato en validación, entrenándolo solo con el entrenamiento y sin las filas sin historia (D18)."""
    if conjunto == "prueba":
        raise ValueError("el periodo de prueba no se toca en este paso")
    if conjunto != "validacion":
        raise ValueError(f"conjunto desconocido: {conjunto!r}; solo se evalúa en validación")
    etiquetas = particion(variables["periodo"], granularidad)
    entrenamiento = variables[etiquetas == "entrenamiento"].dropna(subset=columnas_variables(granularidad))
    evaluado = variables[etiquetas == "validacion"]  # ninguna fila de la prueba llega a un candidato
    resultados = {}
    for nombre, candidato in candidatos.items():
        datos = evaluado[["periodo", "id_colonia", "etiqueta"]].assign(puntaje=candidato(entrenamiento, evaluado).to_numpy())
        por_periodo = metricas_por_periodo(datos)
        umbral = elegir_umbral(datos)
        resultados[nombre] = {"resumen": resumir(por_periodo), "por_mes": resumir_por_mes(por_periodo), "umbral": umbral,
                              "f1": f1_con_umbral(datos, umbral), "pr_auc": pr_auc(datos)}
    return resultados


def candidatos_baseline(granularidad: str) -> dict[str, Candidato]:
    """Los baselines no aprenden: su puntaje ya viene en las columnas `baseline_*` (ver baseline.agregar_baselines)."""
    columnas = {"MEDIA_MOVIL": "baseline_media_movil", "ALEATORIO": "baseline_aleatorio"}
    if granularidad == "dia":
        columnas["MISMO_DIA_SEMANA"] = "baseline_mismo_dia"
    return {nombre: (lambda e, p, c=columna: p[c]) for nombre, columna in columnas.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--granularidad", choices=config.GRANULARIDADES, required=True)
    parser.add_argument("--hasta", help="último día con datos (YYYY-MM-DD); por defecto, el corte automático")
    args = parser.parse_args()
    g = args.granularidad
    panel, reporte = construir_panel(leer_vista(crear_engine()), g, args.hasta)
    etiquetado = etiquetar(panel, g)
    variables, sin_historia = descartar_sin_historia(agregar_baselines(construir_variables(etiquetado, g), etiquetado, g), g)
    resultados = evaluar(variables, g, candidatos_baseline(g))
    print(f"granularidad={g} conjunto=validacion corte={reporte['corte']} hash_dataset={hash_panel(panel)} filas_sin_historia={sin_historia}")
    for nombre, r in resultados.items():
        print(f"\n{nombre}: umbral={r['umbral']:.4f} f1={r['f1']:.4f} pr_auc={r['pr_auc']:.4f} "
              f"periodos={r['resumen']['periodos_evaluados']} excluidos={r['resumen']['periodos_excluidos_sin_positivos']}")
        print(pd.Series({k: v for k, v in r["resumen"].items() if k.startswith(("recall", "precision"))}).round(4).to_string())
        print("por mes:\n" + r["por_mes"].round(4).to_string())


if __name__ == "__main__":
    main()
