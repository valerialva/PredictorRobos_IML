"""Protocolo de validación: periodos sin traslape, Recall@K y Precision@K por periodo, F1 con umbral de validación y PR-AUC
(D19, D20, docs/ml/protocolo_validacion.md).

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
from . import corridas
from .db import crear_engine
from .etiqueta import etiquetar
from .panel import construir_panel, hash_panel, leer_vista
from .variables import columnas_variables, construir_variables, descartar_sin_historia

# Un candidato recibe (entrenamiento, evaluado) y devuelve el puntaje de cada fila evaluada (más alto = más riesgo).
Candidato = Callable[[pd.DataFrame, pd.DataFrame], pd.Series]


def particion(periodos: pd.Series, granularidad: str, corte: str | None = None) -> pd.Series:
    """Conjunto de cada periodo según su fecha: el día, o el lunes de la semana (una semana pertenece al periodo en que cae su lunes).

    Cada periodo cae en un solo conjunto, así que no se traslapan. Una semana que cruza el límite entre dos
    conjuntos cuenta completa en el de su lunes, aunque sus últimos días sean ya del siguiente. La prueba llega hasta `corte` (D23) o, sin él, hasta el último periodo.
    """
    config.validar_granularidad(granularidad)
    etiquetas = pd.Series("descartado", index=periodos.index)  # solo lo anterior a 2020
    fin_prueba = str(corte) if corte else periodos.max()
    conjuntos = {"entrenamiento": config.ENTRENAMIENTO, "validacion": config.VALIDACION, "prueba": (config.PRUEBA_INICIO, fin_prueba)}
    for nombre, (inicio, fin) in conjuntos.items():
        etiquetas[(periodos >= pd.Timestamp(inicio)) & (periodos <= pd.Timestamp(fin))] = nombre
    return etiquetas


def colonias_conocidas(datos: pd.DataFrame, hasta: str) -> set[int]:
    """R18 (D24): las colonias con al menos un robo hasta `hasta` (con `semana`, hasta el lunes de la semana). El universo de cada
    medición es el que se conocía al terminar su entrenamiento: una colonia que aparece después no entra a la malla ni al ranking."""
    visto = datos[(datos["periodo"] <= pd.Timestamp(hasta)) & (datos["robos"] > 0)]
    return set(visto["id_colonia"])


def en_universo(datos: pd.DataFrame, historia: pd.DataFrame, hasta: str) -> pd.DataFrame:
    """Las filas de `datos` cuya colonia ya tenía robos en `historia` hasta `hasta`."""
    return datos[datos["id_colonia"].isin(colonias_conocidas(historia, hasta))]


def metricas_por_periodo(datos: pd.DataFrame, ks: tuple[int, ...] = config.KS) -> pd.DataFrame:
    """Recall@K y Precision@K de cada periodo. `datos`: periodo, etiqueta y puntaje.

    Los empates se miden con el valor esperado de desempatar al azar: si el corte de K cae dentro de un grupo
    de m colonias con p positivas y quedan s lugares, se cuentan s*p/m aciertos. No depende del orden de las
    filas ni de la semilla.
    """
    if "pasos" in datos.columns:  # filas apiladas de un grupo de horizonte (SC-008): cada paso se mide aparte y se promedia por periodo
        return _promediar_pasos({h: metricas_por_periodo(d.drop(columns="pasos"), ks) for h, d in datos.groupby("pasos")})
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


def _promediar_pasos(por_paso: dict[int, pd.DataFrame]) -> pd.DataFrame:
    """Un renglón por periodo: el promedio de las métricas de los pasos del grupo."""
    return pd.concat(por_paso.values()).groupby(level=0).mean().rename_axis("periodo")


def _columnas_metricas(por_periodo: pd.DataFrame) -> list[str]:
    return [c for c in por_periodo.columns if c.startswith(("recall_at_", "precision_at_"))]


def resumir(por_periodo: pd.DataFrame) -> dict[str, float]:
    """Promedio por periodo de cada métrica. Los periodos sin positivos no tienen recall y quedan fuera de todo."""
    con_positivos = por_periodo[por_periodo["n_positivos"] > 0]
    resumen = {c: float(con_positivos[c].mean()) for c in _columnas_metricas(por_periodo)}
    return resumen | {"periodos_evaluados": len(con_positivos), "periodos_excluidos_sin_positivos": len(por_periodo) - len(con_positivos)}


def _resumir_por(por_periodo: pd.DataFrame, etiquetas: pd.Index) -> pd.DataFrame:
    con_positivos = por_periodo["n_positivos"] > 0
    medias = por_periodo[con_positivos].groupby(etiquetas[con_positivos])[_columnas_metricas(por_periodo)].mean()
    medias["periodos_evaluados"] = con_positivos.groupby(etiquetas).sum()
    return medias


def resumir_por_mes(por_periodo: pd.DataFrame) -> pd.DataFrame:
    """Lo mismo que `resumir`, por mes (con semana, el mes del lunes)."""
    return _resumir_por(por_periodo, por_periodo.index.to_period("M").astype(str)).rename_axis("mes")


def resumir_por_trimestre(por_periodo: pd.DataFrame) -> pd.DataFrame:
    """Lo mismo que `resumir`, por trimestre (con semana, el del lunes), con etiquetas como 2025-T1."""
    trimestre = pd.Index(por_periodo.index.year.astype(str) + "-T" + por_periodo.index.quarter.astype(str))
    return _resumir_por(por_periodo, trimestre).rename_axis("trimestre")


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


def _resultado(datos: pd.DataFrame, umbral: float) -> dict:
    """Con la columna `pasos` (grupo de horizonte) el resumen promedia los pasos y `por_pasos` trae el resumen de cada uno."""
    por_paso = {int(h): metricas_por_periodo(d.drop(columns="pasos")) for h, d in datos.groupby("pasos")} if "pasos" in datos.columns else {}
    por_periodo = _promediar_pasos(por_paso) if por_paso else metricas_por_periodo(datos)
    extra = {"por_pasos": {h: resumir(m) for h, m in por_paso.items()}} if por_paso else {}
    return {"resumen": resumir(por_periodo), "por_periodo": por_periodo, "por_mes": resumir_por_mes(por_periodo),
            "por_trimestre": resumir_por_trimestre(por_periodo), "umbral": umbral, "f1": f1_con_umbral(datos, umbral), "pr_auc": pr_auc(datos)} | extra


def evaluar(variables: pd.DataFrame, granularidad: str, candidatos: dict[str, Candidato], conjunto: str = "validacion") -> dict[str, dict]:
    """Evalúa cada candidato en validación, entrenándolo solo con el entrenamiento y sin las filas sin historia (D18)."""
    if conjunto == "prueba":
        raise ValueError("el periodo de prueba no se toca en este paso")
    if conjunto != "validacion":
        raise ValueError(f"conjunto desconocido: {conjunto!r}; solo se evalúa en validación")
    etiquetas = particion(variables["periodo"], granularidad)
    conocidas = colonias_conocidas(variables, config.ENTRENAMIENTO[1])  # R18: solo las colonias conocidas al terminar el entrenamiento
    entrenamiento = variables[(etiquetas == "entrenamiento") & variables["id_colonia"].isin(conocidas)].dropna(subset=columnas_variables(granularidad))
    evaluado = variables[(etiquetas == "validacion") & variables["id_colonia"].isin(conocidas)]  # ninguna fila de la prueba llega a un candidato
    resultados = {}
    for nombre, candidato in candidatos.items():
        datos = evaluado[["periodo", "id_colonia", "etiqueta", *(["pasos"] if "pasos" in evaluado else [])]].assign(puntaje=candidato(entrenamiento, evaluado).to_numpy())
        resultados[nombre] = _resultado(datos, elegir_umbral(datos))
    return resultados


def evaluar_prueba(variables: pd.DataFrame, granularidad: str, candidatos: dict[str, Candidato], umbrales: dict[str, float],
                   confirmado: bool = False) -> dict[str, dict]:
    """Mide en la prueba (2026), una sola vez, con candidatos entrenados con 2020 a 2025. El umbral de F1 de cada uno
    viene de validación (`umbrales`): no se vuelve a elegir con los datos de prueba."""
    if not confirmado:
        raise ValueError("la prueba se mide una sola vez: pasa confirmado=True cuando el modelo y el umbral ya estén elegidos")
    etiquetas = particion(variables["periodo"], granularidad)
    conocidas = colonias_conocidas(variables, config.VALIDACION[1])  # R18: las conocidas al terminar el entrenamiento final
    entrenamiento = variables[etiquetas.isin(["entrenamiento", "validacion"]) & variables["id_colonia"].isin(conocidas)].dropna(subset=columnas_variables(granularidad))
    evaluado = variables[(etiquetas == "prueba") & variables["id_colonia"].isin(conocidas)]
    resultados = {}
    for nombre, candidato in candidatos.items():
        datos = evaluado[["periodo", "id_colonia", "etiqueta", *(["pasos"] if "pasos" in evaluado else [])]].assign(puntaje=candidato(entrenamiento, evaluado).to_numpy())
        resultados[nombre] = _resultado(datos, umbrales[nombre])
    return resultados


def promedio_recall(resultado: dict) -> float:
    """Promedio de Recall@K sobre los K de `config.KS` (D21), a partir del resumen de un resultado de `evaluar`."""
    return float(np.mean([resultado["resumen"][f"recall_at_{k}"] for k in config.KS]))


def recall_por_mes(resultado: dict) -> pd.Series:
    return resultado["por_mes"][[f"recall_at_{k}" for k in config.KS]].mean(axis=1)


def cumple_regla(resultados: dict[str, dict], candidato: str, baselines: tuple[str, ...]) -> dict:
    """Regla de selección D21: el candidato mejora el promedio de Recall@K del mejor baseline y gana al menos
    `MESES_A_GANAR` meses (con un promedio mensual estrictamente mayor). El aleatorio nunca cuenta como baseline."""
    mejor = max((b for b in baselines if b != "ALEATORIO"), key=lambda b: promedio_recall(resultados[b]))
    ganados = int((recall_por_mes(resultados[candidato]) > recall_por_mes(resultados[mejor])).sum())
    promedio_candidato, promedio_baseline = promedio_recall(resultados[candidato]), promedio_recall(resultados[mejor])
    return {"cumple": promedio_candidato > promedio_baseline and ganados >= config.MESES_A_GANAR, "mejor_baseline": mejor,
            "promedio_candidato": promedio_candidato, "promedio_baseline": promedio_baseline,
            "meses_ganados": ganados, "meses": len(resultados[candidato]["por_mes"])}


def candidatos_baseline(granularidad: str) -> dict[str, Candidato]:
    """Los baselines no aprenden: su puntaje ya viene en las columnas `baseline_*` (ver baseline.agregar_baselines)."""
    if granularidad == "dia":
        columnas = {"MEDIA_MOVIL": "baseline_media_movil", "MISMO_DIA_SEMANA": "baseline_mismo_dia", "ALEATORIO": "baseline_aleatorio"}
    else:
        columnas = {"MEDIA_MOVIL_4": "baseline_media_movil", "MEDIA_MOVIL_8": "baseline_media_movil_8", "ALEATORIO": "baseline_aleatorio"}
    return {nombre: (lambda e, p, c=columna: p[c]) for nombre, columna in columnas.items()}


def encabezado(granularidad: str, corte: str, hash_dataset: str, sin_historia: int) -> str:
    return f"granularidad={granularidad} conjunto=validacion corte={corte} hash_dataset={hash_dataset} semilla={config.SEMILLA} filas_sin_historia={sin_historia}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--granularidad", choices=config.GRANULARIDADES, required=True)
    parser.add_argument("--hasta", help="último día con datos (YYYY-MM-DD); por defecto, el corte automático")
    args = parser.parse_args()
    g = args.granularidad
    with corridas.registrar("EVALUAR", g, parametros={"hasta": args.hasta}) as c:
        panel, reporte = construir_panel(leer_vista(crear_engine()), g, args.hasta)
        etiquetado = etiquetar(panel, g)
        variables, sin_historia = descartar_sin_historia(agregar_baselines(construir_variables(etiquetado, g), etiquetado, g), g)
        resultados = evaluar(variables, g, candidatos_baseline(g))
        c.update(hash_dataset=hash_panel(panel), corte=reporte["corte"], resultado={"filas_sin_historia": sin_historia, "promedio_recall": {n: promedio_recall(r) for n, r in resultados.items()}})
    print(encabezado(g, reporte["corte"], hash_panel(panel), sin_historia))
    for nombre, r in resultados.items():
        print(f"\n{nombre}: umbral={r['umbral']:.4f} f1={r['f1']:.4f} pr_auc={r['pr_auc']:.4f} "
              f"periodos={r['resumen']['periodos_evaluados']} excluidos={r['resumen']['periodos_excluidos_sin_positivos']}")
        print(pd.Series({k: v for k, v in r["resumen"].items() if k.startswith(("recall", "precision"))}).round(4).to_string())
        print("por mes:\n" + r["por_mes"].round(4).to_string())


if __name__ == "__main__":
    main()
