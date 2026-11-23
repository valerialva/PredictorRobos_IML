"""Candidatos: Poisson sobre el conteo, HistGradientBoosting y regresión logística sobre la etiqueta (D21, docs/ml/plan_modelos.md).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES). Se entrenan con el entrenamiento (sin las filas sin
historia) y se evalúan solo en validación con `evaluar`. Semilla fija; se guardan parámetros, tiempos y columnas.
Uso: docker compose run --rm pipeline python -m pipeline.modelos   (corre la rejilla y escribe docs/ml/reporte_modelos.md)
"""
import hashlib
import itertools
import json
import time
from pathlib import Path
from collections.abc import Callable

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from . import config
from . import evaluar as ev
from . import corridas, horizonte
from .variables import columnas_largas, columnas_variables

NOMBRES = ("POISSON", "HGB", "LOGISTICA", "HGB_POISSON")  # HGB_POISSON (SC-012, D30): gradient boosting sobre el conteo con pérdida Poisson
CATEGORICAS = {"dia": ["dia_semana", "mes"], "semana": ["mes"]}  # el resto de las variables son numéricas
# Rejillas de docs/ml/plan_modelos.md, de la combinación más simple a la más compleja (el empate se resuelve por ese orden).
REJILLAS: dict[str, list[dict]] = {
    "POISSON": [{"alpha": a} for a in (1.0, 0.1, 0.01, 0.001, 0.0001)],
    "HGB": [{"learning_rate": lr, "max_leaf_nodes": hojas, "max_iter": it, "class_weight": cw}
            for lr, hojas, it, cw in itertools.product((0.05, 0.1), (15, 31), (100, 300), (None, "balanced"))],
    "LOGISTICA": [{"C": c} for c in (0.01, 0.1, 1.0, 10.0)],
    "HGB_POISSON": [{"learning_rate": 0.1, "max_leaf_nodes": hojas, "max_iter": it} for it, hojas in itertools.product((100, 300), (15, 31))],
}


# Grupos de varios pasos (SC-008): cada ajuste apila filas de dos pasos y la rejilla completa de HGB (16) no cabe en el tiempo; se usan las 4
# combinaciones de aprendizaje 0.1 y 100 iteraciones (hojas 15 y 31, con y sin pesos de clase). Poisson y logística son rápidos: rejilla completa.
REJILLA_HGB_CORTA = [c for c in REJILLAS["HGB"] if c["learning_rate"] == 0.1 and c["max_iter"] == 100]
REJILLA_HGB_POISSON_CORTA = [c for c in REJILLAS["HGB_POISSON"] if c["max_iter"] == 100]


def rejilla(nombre: str, grupo: tuple[int, int] | None = None) -> list[dict]:
    """La rejilla de D21; la corta de HGB si el grupo de horizonte tiene más de un paso."""
    if grupo is not None and grupo[0] != grupo[1] and nombre in ("HGB", "HGB_POISSON"):
        return REJILLA_HGB_CORTA if nombre == "HGB" else REJILLA_HGB_POISSON_CORTA
    return REJILLAS[nombre]


def columnas_modelo(granularidad: str, con_pasos: bool = False) -> list[str]:
    """Las únicas columnas que ve un modelo: las variables de D18 y las de memoria larga de D30 (nunca `robos`, `etiqueta`, `periodo` ni
    `id_colonia`); con `con_pasos`, también `pasos` (modelos por grupo de horizonte)."""
    base = columnas_variables(granularidad)
    return [*base, *columnas_largas(granularidad), *(["pasos"] if con_pasos else [])]


def _preprocesador(granularidad: str, con_pasos: bool = False) -> ColumnTransformer:
    categoricas = CATEGORICAS[config.validar_granularidad(granularidad)]
    numericas = [c for c in columnas_modelo(granularidad, con_pasos) if c not in categoricas]
    return ColumnTransformer([("categorias", OneHotEncoder(handle_unknown="ignore"), categoricas), ("numeros", StandardScaler(), numericas)])


def crear(nombre: str, granularidad: str, parametros: dict, con_pasos: bool = False):
    """Estimador sin entrenar. `HGB` no usa parada temprana: la que trae separa filas al azar y mezclaría fechas."""
    if nombre == "POISSON":
        return Pipeline([("prep", _preprocesador(granularidad, con_pasos)), ("modelo", PoissonRegressor(max_iter=500, **parametros))])
    if nombre == "HGB":
        return HistGradientBoostingClassifier(min_samples_leaf=200, l2_regularization=0.0, early_stopping=False,
                                              categorical_features=CATEGORICAS[config.validar_granularidad(granularidad)],
                                              random_state=config.SEMILLA, **parametros)
    if nombre == "HGB_POISSON":
        return HistGradientBoostingRegressor(loss="poisson", min_samples_leaf=200, l2_regularization=0.0, early_stopping=False,
                                             categorical_features=CATEGORICAS[config.validar_granularidad(granularidad)], random_state=config.SEMILLA, **parametros)
    if nombre == "LOGISTICA":
        return Pipeline([("prep", _preprocesador(granularidad, con_pasos)), ("modelo", LogisticRegression(max_iter=500, random_state=config.SEMILLA, **parametros))])
    raise ValueError(f"candidato desconocido: {nombre!r}; usa uno de {NOMBRES}")


def _puntuar(nombre: str, estimador, X: pd.DataFrame) -> np.ndarray:
    """Puntaje para ordenar las colonias: la tasa esperada (Poisson) o la probabilidad de ser positiva."""
    return estimador.predict(X) if nombre in ("POISSON", "HGB_POISSON") else estimador.predict_proba(X)[:, 1]


def candidato(nombre: str, granularidad: str, parametros: dict, registro: dict, con_pasos: bool = False) -> ev.Candidato:
    """Candidato para `evaluar`: entrena con el entrenamiento y puntúa el periodo evaluado. Llena `registro` con los
    parámetros, la semilla, las columnas, el periodo de entrenamiento, el tiempo y el estimador entrenado."""
    columnas = columnas_modelo(granularidad, con_pasos)

    def ajustar_y_puntuar(entrenamiento: pd.DataFrame, evaluado: pd.DataFrame) -> pd.Series:
        objetivo = entrenamiento["robos" if nombre in ("POISSON", "HGB_POISSON") else "etiqueta"]  # el objetivo, solo del entrenamiento
        estimador = crear(nombre, granularidad, parametros, con_pasos)
        inicio = time.perf_counter()
        estimador.fit(entrenamiento[columnas], objetivo)
        registro.update(parametros=parametros, semilla=config.SEMILLA, columnas=columnas, filas_entrenamiento=len(entrenamiento),
                        periodo_entrenamiento=(str(entrenamiento["periodo"].min().date()), str(entrenamiento["periodo"].max().date())),
                        tiempo_entrenamiento_s=time.perf_counter() - inicio, estimador=estimador,
                        predecir=lambda X: pd.Series(_puntuar(nombre, estimador, X[columnas]), index=X.index))
        return pd.Series(_puntuar(nombre, estimador, evaluado[columnas]), index=evaluado.index)

    return ajustar_y_puntuar


def buscar(variables: pd.DataFrame, granularidad: str, nombre: str, rejilla: list[dict] | None = None, con_pasos: bool = False) -> pd.DataFrame:
    """Prueba cada combinación de la rejilla en validación. Devuelve una fila por combinación, la mejor primero
    (mayor promedio de Recall@K; en empate, la más simple, que es la que va antes en la rejilla)."""
    filas = []
    for orden, parametros in enumerate(REJILLAS[nombre] if rejilla is None else rejilla):
        registro: dict = {}
        resultado = ev.evaluar(variables, granularidad, {nombre: candidato(nombre, granularidad, parametros, registro, con_pasos)})[nombre]
        filas.append({"parametros": parametros, "promedio_recall": ev.promedio_recall(resultado),
                      "tiempo_entrenamiento_s": registro["tiempo_entrenamiento_s"], "orden": orden, "resultado": resultado, "registro": registro})
    return pd.DataFrame(filas).sort_values(["promedio_recall", "orden"], ascending=[False, True]).reset_index(drop=True)


def importancia_permutacion(predecir: Callable[[pd.DataFrame], pd.Series], evaluado: pd.DataFrame, granularidad: str,
                            repeticiones: int = 5, con_pasos: bool = False) -> pd.DataFrame:
    """Cuánto cae el promedio de Recall@K en validación al barajar una variable (entre todas las filas), con semilla fija."""
    columnas = columnas_modelo(granularidad, con_pasos)
    datos = evaluado[["periodo", "id_colonia", "etiqueta", *(["pasos"] if con_pasos else [])]]

    def promedio(X: pd.DataFrame) -> float:
        por_periodo = ev.metricas_por_periodo(datos.assign(puntaje=predecir(X).to_numpy()))
        return ev.promedio_recall({"resumen": ev.resumir(por_periodo)})

    base, azar = promedio(evaluado[columnas]), np.random.default_rng(config.SEMILLA)
    filas = []
    for columna in columnas:
        caidas = []
        for _ in range(repeticiones):
            X = evaluado[columnas].copy()
            X[columna] = azar.permutation(X[columna].to_numpy())
            caidas.append(base - promedio(X))
        filas.append({"variable": columna, "caida_media": float(np.mean(caidas)), "caida_desv": float(np.std(caidas))})
    return pd.DataFrame(filas).sort_values("caida_media", ascending=False, kind="stable").reset_index(drop=True)


def elegir_modelo(reglas: dict[str, dict]) -> str | None:
    """De los candidatos que cumplen D21, el de mayor promedio de Recall@K; `None` si ninguno cumple (sigue el baseline)."""
    cumplen = {n: r["promedio_candidato"] for n, r in reglas.items() if r["cumple"]}
    return max(cumplen, key=cumplen.get) if cumplen else None


def decidir_oficial(reglas: dict[str, dict], parametros: dict[str, dict], mejor_baseline: str) -> dict:
    """El modelo oficial: el candidato que avanza por D21 o, si ninguno cumple, el mejor baseline."""
    elegido = elegir_modelo(reglas)
    return {"modelo": elegido or mejor_baseline, "parametros": parametros[elegido] if elegido else {}, "mejor_baseline": mejor_baseline}


def _sufijo(grupo: tuple[int, int] | None) -> str:
    return "" if grupo is None or grupo[0] == grupo[1] else f"_{grupo[0]}-{grupo[1]}"  # el grupo de un paso conserva los nombres de siempre


def guardar_oficial(granularidad: str, oficial: dict, directorio: Path = config.ARTEFACTOS, hash_dataset: str | None = None,
                    grupo: tuple[int, int] | None = None) -> Path:
    """Con `hash_dataset` guarda también el hash y la semilla de la decisión: `predecir` se niega a usarla con otros datos (R19)."""
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / f"oficial_{granularidad}{_sufijo(grupo)}.json"
    extra = {"hash_dataset": hash_dataset, "semilla": config.SEMILLA} if hash_dataset else {}
    ruta.write_text(json.dumps(oficial | extra, indent=2), encoding="utf-8")
    return ruta


def leer_oficial(granularidad: str, directorio: Path = config.ARTEFACTOS, grupo: tuple[int, int] | None = None) -> dict:
    return json.loads((directorio / f"oficial_{granularidad}{_sufijo(grupo)}.json").read_text(encoding="utf-8"))


def ruta_artefacto(directorio: Path, granularidad: str, nombre: str, hash_dataset: str, parametros: dict, grupo: tuple[int, int] | None = None) -> Path:
    """Archivo `.joblib` de un modelo entrenado: el nombre lleva el hash del dataset y el de los parámetros, así que ninguna corrida pisa otra (R19)."""
    huella = hashlib.sha256(json.dumps(parametros, sort_keys=True, default=str).encode()).hexdigest()[:8]
    return directorio / f"{granularidad}{_sufijo(grupo)}_{nombre}_{hash_dataset[:12]}_{huella}.joblib"


def correr(variables: pd.DataFrame, granularidad: str, hash_dataset: str, grupo: tuple[int, int] | None = None) -> dict:
    """Baselines, rejillas de los tres candidatos, regla D21 e importancia del mejor, todo en validación.
    Con `grupo` (SC-008), `variables` trae las filas apiladas de sus pasos (columna `pasos`) y todo se decide dentro del grupo."""
    con_pasos = grupo is not None and grupo[0] != grupo[1]
    baselines = ev.evaluar(variables, granularidad, ev.candidatos_baseline(granularidad))
    busqueda = {nombre: buscar(variables, granularidad, nombre, rejilla(nombre, grupo), con_pasos) for nombre in NOMBRES}
    resultados = dict(baselines)
    for nombre, b in busqueda.items():  # la mejor combinación de cada candidato
        mejor = b.iloc[0]
        resultados[nombre] = {**mejor["resultado"], "tiempo_entrenamiento_s": mejor["tiempo_entrenamiento_s"], "parametros": mejor["parametros"]}
    reglas = {n: ev.cumple_regla(resultados, n, tuple(baselines)) for n in NOMBRES}
    mejor_baseline = max((b for b in baselines if b != "ALEATORIO"), key=lambda b: ev.promedio_recall(baselines[b]))
    oficial = decidir_oficial(reglas, {n: busqueda[n].iloc[0]["parametros"] for n in NOMBRES}, mejor_baseline)
    guardar_oficial(granularidad, oficial, hash_dataset=hash_dataset, grupo=grupo)  # lo lee pipeline.predecir
    mejor = max(NOMBRES, key=lambda n: ev.promedio_recall(resultados[n]))
    registro = busqueda[mejor].iloc[0]["registro"]
    etiquetas = ev.particion(variables["periodo"], granularidad)
    importancia = importancia_permutacion(registro["predecir"], ev.en_universo(variables[etiquetas == "validacion"], variables, config.ENTRENAMIENTO[1]), granularidad,
                                       con_pasos=con_pasos)
    config.ARTEFACTOS.mkdir(parents=True, exist_ok=True)
    joblib.dump(registro["estimador"], ruta_artefacto(config.ARTEFACTOS, granularidad, mejor, hash_dataset, busqueda[mejor].iloc[0]["parametros"], grupo))
    return {"resultados": resultados, "reglas": reglas, "importancia": importancia, "mejor": mejor, "oficial": oficial,
            "busqueda": {n: b.drop(columns=["resultado", "registro", "orden"]) for n, b in busqueda.items()}}


def variables_del_grupo(panel_etiquetado: pd.DataFrame, granularidad: str, grupo: tuple[int, int]) -> pd.DataFrame:
    """Variables y baselines del grupo sin las filas sin historia: las de sus pasos de muestra apiladas (columna `pasos`); un grupo de un paso
    es el de siempre, sin esa columna."""
    v = horizonte.variables_por_pasos(panel_etiquetado, granularidad, horizonte.pasos_muestra(grupo))
    v = v.dropna(subset=columnas_variables(granularidad)).reset_index(drop=True)
    return v if grupo[0] != grupo[1] else v.drop(columns="pasos")


def main() -> None:
    import argparse
    from . import reporte  # reporte usa `elegir_modelo` de este módulo: se importa aquí para evitar un ciclo
    from .db import crear_engine
    from .etiqueta import etiquetar
    from .panel import HASH_ALGORITMO, construir_panel, hash_panel, leer_vista
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--granularidad", choices=config.GRANULARIDADES, help="solo esta granularidad (el reporte se escribe como parcial)")
    parser.add_argument("--grupo", help="solo este grupo de pasos, p. ej. 2-7 (el reporte se escribe como parcial)")
    args = parser.parse_args()
    registros = leer_vista(crear_engine())
    secciones = {}
    for g in ((args.granularidad,) if args.granularidad else config.GRANULARIDADES):
        panel, panel_reporte = construir_panel(registros, g)
        etiquetado, hash_dataset = etiquetar(panel, g), hash_panel(panel)
        for grupo in config.GRUPOS_HORIZONTE[g]:
            if args.grupo and args.grupo != f"{grupo[0]}-{grupo[1]}":
                continue
            with corridas.registrar("MODELOS", g, grupo, {"pasos_muestra": horizonte.pasos_muestra(grupo)}) as c:
                r = correr(variables_del_grupo(etiquetado, g, grupo), g, hash_dataset, grupo)
                c.update(hash_dataset=hash_dataset, hash_algoritmo=HASH_ALGORITMO, corte=panel_reporte["corte"],
                         resultado={"oficial": r["oficial"], "avanza": elegir_modelo(r["reglas"]), "reglas": r["reglas"]})
            secciones[(g, grupo)] = reporte.seccion_modelos(g, r["resultados"], r["reglas"], r["importancia"], r["mejor"], r["busqueda"],
                                                            {"corte": panel_reporte["corte"], "hash_dataset": hash_dataset}, grupo)
            print(f"{g} {grupo}: mejor candidato {r['mejor']}; avanza: {elegir_modelo(r['reglas'])}", flush=True)
    config.REPORTES.mkdir(parents=True, exist_ok=True)
    ruta = config.REPORTES / ("reporte_modelos_parcial.md" if args.granularidad or args.grupo else "reporte_modelos.md")
    ruta.write_text(reporte.documento_modelos(secciones), encoding="utf-8")
    print(f"escrito {ruta}")


if __name__ == "__main__":
    main()
