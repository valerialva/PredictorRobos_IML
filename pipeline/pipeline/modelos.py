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
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from . import config
from . import evaluar as ev
from .variables import columnas_variables

NOMBRES = ("POISSON", "HGB", "LOGISTICA")
CATEGORICAS = {"dia": ["dia_semana", "mes"], "semana": ["mes"]}  # el resto de las variables son numéricas
# Rejillas de docs/ml/plan_modelos.md, de la combinación más simple a la más compleja (el empate se resuelve por ese orden).
REJILLAS: dict[str, list[dict]] = {
    "POISSON": [{"alpha": a} for a in (1.0, 0.1, 0.01, 0.001, 0.0001)],
    "HGB": [{"learning_rate": lr, "max_leaf_nodes": hojas, "max_iter": it, "class_weight": cw}
            for lr, hojas, it, cw in itertools.product((0.05, 0.1), (15, 31), (100, 300), (None, "balanced"))],
    "LOGISTICA": [{"C": c} for c in (0.01, 0.1, 1.0, 10.0)],
}


def columnas_modelo(granularidad: str, con_pasos: bool = False) -> list[str]:
    """Las únicas columnas que ve un modelo: las variables de D18 (nunca `robos`, `etiqueta`, `periodo` ni `id_colonia`);
    con `con_pasos`, también `pasos` (modelos por grupo de horizonte)."""
    return columnas_variables(granularidad, con_pasos)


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
    if nombre == "LOGISTICA":
        return Pipeline([("prep", _preprocesador(granularidad, con_pasos)), ("modelo", LogisticRegression(max_iter=500, random_state=config.SEMILLA, **parametros))])
    raise ValueError(f"candidato desconocido: {nombre!r}; usa uno de {NOMBRES}")


def _puntuar(nombre: str, estimador, X: pd.DataFrame) -> np.ndarray:
    """Puntaje para ordenar las colonias: la tasa esperada (Poisson) o la probabilidad de ser positiva."""
    return estimador.predict(X) if nombre == "POISSON" else estimador.predict_proba(X)[:, 1]


def candidato(nombre: str, granularidad: str, parametros: dict, registro: dict, con_pasos: bool = False) -> ev.Candidato:
    """Candidato para `evaluar`: entrena con el entrenamiento y puntúa el periodo evaluado. Llena `registro` con los
    parámetros, la semilla, las columnas, el periodo de entrenamiento, el tiempo y el estimador entrenado."""
    columnas = columnas_modelo(granularidad, con_pasos)

    def ajustar_y_puntuar(entrenamiento: pd.DataFrame, evaluado: pd.DataFrame) -> pd.Series:
        objetivo = entrenamiento["robos" if nombre == "POISSON" else "etiqueta"]  # el objetivo, solo del entrenamiento
        estimador = crear(nombre, granularidad, parametros, con_pasos)
        inicio = time.perf_counter()
        estimador.fit(entrenamiento[columnas], objetivo)
        registro.update(parametros=parametros, semilla=config.SEMILLA, columnas=columnas, filas_entrenamiento=len(entrenamiento),
                        periodo_entrenamiento=(str(entrenamiento["periodo"].min().date()), str(entrenamiento["periodo"].max().date())),
                        tiempo_entrenamiento_s=time.perf_counter() - inicio, estimador=estimador,
                        predecir=lambda X: pd.Series(_puntuar(nombre, estimador, X[columnas]), index=X.index))
        return pd.Series(_puntuar(nombre, estimador, evaluado[columnas]), index=evaluado.index)

    return ajustar_y_puntuar


def buscar(variables: pd.DataFrame, granularidad: str, nombre: str, rejilla: list[dict] | None = None) -> pd.DataFrame:
    """Prueba cada combinación de la rejilla en validación. Devuelve una fila por combinación, la mejor primero
    (mayor promedio de Recall@K; en empate, la más simple, que es la que va antes en la rejilla)."""
    filas = []
    for orden, parametros in enumerate(REJILLAS[nombre] if rejilla is None else rejilla):
        registro: dict = {}
        resultado = ev.evaluar(variables, granularidad, {nombre: candidato(nombre, granularidad, parametros, registro)})[nombre]
        filas.append({"parametros": parametros, "promedio_recall": ev.promedio_recall(resultado),
                      "tiempo_entrenamiento_s": registro["tiempo_entrenamiento_s"], "orden": orden, "resultado": resultado, "registro": registro})
    return pd.DataFrame(filas).sort_values(["promedio_recall", "orden"], ascending=[False, True]).reset_index(drop=True)


def importancia_permutacion(predecir: Callable[[pd.DataFrame], pd.Series], evaluado: pd.DataFrame, granularidad: str,
                            repeticiones: int = 5) -> pd.DataFrame:
    """Cuánto cae el promedio de Recall@K en validación al barajar una variable (entre todas las filas), con semilla fija."""
    columnas = columnas_modelo(granularidad)
    datos = evaluado[["periodo", "id_colonia", "etiqueta"]]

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


def guardar_oficial(granularidad: str, oficial: dict, directorio: Path = config.ARTEFACTOS, hash_dataset: str | None = None) -> Path:
    """Con `hash_dataset` guarda también el hash y la semilla de la decisión: `predecir` se niega a usarla con otros datos (R19)."""
    directorio.mkdir(parents=True, exist_ok=True)
    ruta = directorio / f"oficial_{granularidad}.json"
    extra = {"hash_dataset": hash_dataset, "semilla": config.SEMILLA} if hash_dataset else {}
    ruta.write_text(json.dumps(oficial | extra, indent=2), encoding="utf-8")
    return ruta


def leer_oficial(granularidad: str, directorio: Path = config.ARTEFACTOS) -> dict:
    return json.loads((directorio / f"oficial_{granularidad}.json").read_text(encoding="utf-8"))


def ruta_artefacto(directorio: Path, granularidad: str, nombre: str, hash_dataset: str, parametros: dict) -> Path:
    """Archivo `.joblib` de un modelo entrenado: el nombre lleva el hash del dataset y el de los parámetros, así que ninguna corrida pisa otra (R19)."""
    huella = hashlib.sha256(json.dumps(parametros, sort_keys=True, default=str).encode()).hexdigest()[:8]
    return directorio / f"{granularidad}_{nombre}_{hash_dataset[:12]}_{huella}.joblib"


def correr(variables: pd.DataFrame, granularidad: str, hash_dataset: str) -> dict:
    """Baselines, rejillas de los tres candidatos, regla D21 e importancia del mejor, todo en validación."""
    baselines = ev.evaluar(variables, granularidad, ev.candidatos_baseline(granularidad))
    busqueda = {nombre: buscar(variables, granularidad, nombre) for nombre in NOMBRES}
    resultados = dict(baselines)
    for nombre, b in busqueda.items():  # la mejor combinación de cada candidato
        mejor = b.iloc[0]
        resultados[nombre] = {**mejor["resultado"], "tiempo_entrenamiento_s": mejor["tiempo_entrenamiento_s"], "parametros": mejor["parametros"]}
    reglas = {n: ev.cumple_regla(resultados, n, tuple(baselines)) for n in NOMBRES}
    mejor_baseline = max((b for b in baselines if b != "ALEATORIO"), key=lambda b: ev.promedio_recall(baselines[b]))
    oficial = decidir_oficial(reglas, {n: busqueda[n].iloc[0]["parametros"] for n in NOMBRES}, mejor_baseline)
    guardar_oficial(granularidad, oficial, hash_dataset=hash_dataset)  # lo lee pipeline.predecir
    mejor = max(NOMBRES, key=lambda n: ev.promedio_recall(resultados[n]))
    registro = busqueda[mejor].iloc[0]["registro"]
    etiquetas = ev.particion(variables["periodo"], granularidad)
    importancia = importancia_permutacion(registro["predecir"], ev.en_universo(variables[etiquetas == "validacion"], variables, config.ENTRENAMIENTO[1]), granularidad)
    config.ARTEFACTOS.mkdir(parents=True, exist_ok=True)
    joblib.dump(registro["estimador"], ruta_artefacto(config.ARTEFACTOS, granularidad, mejor, hash_dataset, busqueda[mejor].iloc[0]["parametros"]))
    return {"resultados": resultados, "reglas": reglas, "importancia": importancia, "mejor": mejor, "oficial": oficial,
            "busqueda": {n: b.drop(columns=["resultado", "registro", "orden"]) for n, b in busqueda.items()}}


def main() -> None:
    from . import reporte  # reporte usa `elegir_modelo` de este módulo: se importa aquí para evitar un ciclo
    from .db import crear_engine
    from .panel import hash_panel, leer_vista
    registros = leer_vista(crear_engine())
    secciones = {}
    for g in config.GRANULARIDADES:
        variables, panel_reporte, panel = reporte.variables_de(registros, g)
        hash_dataset = hash_panel(panel)
        r = correr(variables, g, hash_dataset)
        secciones[g] = reporte.seccion_modelos(g, r["resultados"], r["reglas"], r["importancia"], r["mejor"], r["busqueda"],
                                               {"corte": panel_reporte["corte"], "hash_dataset": hash_dataset})
        print(f"{g}: mejor candidato {r['mejor']}; avanza: {elegir_modelo(r['reglas'])}", flush=True)
    config.REPORTES.mkdir(parents=True, exist_ok=True)
    ruta = config.REPORTES / "reporte_modelos.md"
    ruta.write_text(reporte.documento_modelos(secciones), encoding="utf-8")
    print(f"escrito {ruta}")


if __name__ == "__main__":
    main()
