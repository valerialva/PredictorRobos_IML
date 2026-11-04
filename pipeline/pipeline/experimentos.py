"""Experimentos para que un candidato pase la regla D21 (SC-011, docs/ml/plan_modelos.md y decisiones D30-D31).

Solo VALIDACION: nunca toca la prueba 2026, no escribe en la base ni crea versiones; solo imprime y escribe docs/ml/reporte_experimentos.md.
Cada experimento es un conjunto de variables; cada modelo, una rejilla corta. Se reporta todo lo probado (no solo el ganador).
Uso: docker compose run --rm pipeline python -m pipeline.experimentos --granularidad semana [--experimentos A,C] [--modelos HGB_CLF,HGB_POISSON]
"""
import argparse
import itertools
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

from . import calendario, config, vecindad
from . import evaluar as ev
from .baseline import agregar_baselines
from .db import crear_engine
from .etiqueta import etiquetar
from .panel import construir_panel, hash_panel, leer_vista
from .variables import columnas_variables, construir_variables, descartar_sin_historia

VENTANAS_LARGAS = {"dia": (28, 56, 91, 182, 365), "semana": (4, 8, 13, 26, 52)}  # medias de periodos anteriores
VIDAS_MEDIAS = {"dia": (7, 28, 91), "semana": (2, 8, 26)}  # promedios exponenciales
MIN_HISTORIA = {"dia": 28, "semana": 4}  # periodos mínimos para que una ventana larga valga (las filas sin esa historia ya se descartan por D18)
CATEGORICAS = {"dia": ["dia_semana", "mes"], "semana": ["mes"]}
EXPERIMENTOS = {"A": "D18 (referencia)", "B": "D18 + ampliadas (calendario y vecindad, D26)", "C": "D18 + memoria larga", "D": "C + puntaje del baseline", "E": "C + ampliadas (calendario y vecindad)"}
REJILLAS = {"HGB_CLF": [{"learning_rate": 0.1, "max_leaf_nodes": h, "max_iter": it, "class_weight": cw}
                        for h, it, cw in itertools.product((15, 31), (100, 300), (None, "balanced"))][:4]
            + [{"learning_rate": 0.05, "max_leaf_nodes": 15, "max_iter": 300, "class_weight": None}],
            "HGB_POISSON": [{"learning_rate": 0.1, "max_leaf_nodes": h, "max_iter": it} for h, it in itertools.product((15, 31), (100, 300))]}


def variables_largas(panel: pd.DataFrame, granularidad: str) -> pd.DataFrame:
    """Variables de memoria larga por (id_colonia, periodo). TODAS parten del conteo desplazado un periodo (`prev`): la fila de D nunca ve D ni lo posterior."""
    g = config.validar_granularidad(granularidad)
    ancho = panel.pivot(index="periodo", columns="id_colonia", values="robos").sort_index().astype(float)
    prev, minp = ancho.shift(1), MIN_HISTORIA[g]
    cols: dict[str, pd.DataFrame] = {}
    for w in VENTANAS_LARGAS[g]:
        cols[f"media_{w}"] = prev.rolling(w, min_periods=min(w, minp)).mean()
    for h in VIDAS_MEDIAS[g]:
        cols[f"ewm_{h}"] = prev.ewm(halflife=h, adjust=False, min_periods=minp).mean()
    cols["tasa_exp"] = prev.expanding(min_periods=minp).mean()
    pos = np.arange(len(ancho))[:, None] * np.ones((1, ancho.shape[1]))
    ultimo = pd.DataFrame(np.where(prev.to_numpy() > 0, pos, np.nan), index=ancho.index, columns=ancho.columns).ffill()
    tope = 365 if g == "dia" else 52
    cols["desde_ultimo"] = pd.DataFrame(pos - ultimo.to_numpy(), index=ancho.index, columns=ancho.columns).clip(upper=tope).fillna(tope)
    if g == "dia":  # el mismo día de la semana en las últimas 8 semanas (prev ya es D-1; D-7k = shift(7k))
        cols["mismo_dia_8"] = sum(ancho.shift(7 * k) for k in range(1, 9)) / 8
    cols["ratio_corto_largo"] = cols[f"ewm_{VIDAS_MEDIAS[g][0]}"] / (cols[f"ewm_{VIDAS_MEDIAS[g][-1]}"] + 1e-3)
    largo = pd.concat({n: d.stack(future_stack=True) for n, d in cols.items()}, axis=1)
    largo.index.names = ["periodo", "id_colonia"]
    return largo.reset_index()


def preparar(g: str, engine) -> tuple[pd.DataFrame, str, str]:
    """Variables de D18 + baselines + ampliadas + memoria larga, sin las filas sin historia. Devuelve (variables, corte, hash)."""
    panel, reporte = construir_panel(leer_vista(engine), g)
    etiquetado = etiquetar(panel, g)
    v = agregar_baselines(construir_variables(etiquetado, g), etiquetado, g)
    v = calendario.agregar_calendario(v, g)
    with engine.connect() as con:
        v = vecindad.agregar_vecindad(v, etiquetado, g, vecindad.vecinos(vecindad.leer_coordenadas(con)))
    v = v.merge(variables_largas(etiquetado, g), on=["periodo", "id_colonia"], how="left")
    v, _ = descartar_sin_historia(v, g)
    return v, reporte["corte"], hash_panel(panel)


def columnas_experimento(clave: str, g: str) -> list[str]:
    base = columnas_variables(g)
    largas = [f"media_{w}" for w in VENTANAS_LARGAS[g]] + [f"ewm_{h}" for h in VIDAS_MEDIAS[g]] + ["tasa_exp", "desde_ultimo", "ratio_corto_largo"] + (["mismo_dia_8"] if g == "dia" else [])
    return {"A": base, "B": columnas_variables(g, ampliadas=True), "C": base + largas, "D": base + largas + ["baseline_media_movil"], "E": columnas_variables(g, ampliadas=True) + largas}[clave]


def candidato(modelo: str, columnas: list[str], g: str, parametros: dict, recencia: float | None = None) -> ev.Candidato:
    """HGB sobre la etiqueta (clasificador) o sobre el conteo con pérdida Poisson (regresor). `recencia` = vida media en años de los pesos de entrenamiento."""
    categoricas = [c for c in CATEGORICAS[g] if c in columnas]
    comunes = dict(min_samples_leaf=200, l2_regularization=0.0, early_stopping=False, categorical_features=categoricas or None, random_state=config.SEMILLA)

    def f(entrenamiento: pd.DataFrame, evaluado: pd.DataFrame) -> pd.Series:
        peso = None
        if recencia:
            anios = (entrenamiento["periodo"].max() - entrenamiento["periodo"]).dt.days / 365.25
            peso = (0.5 ** (anios / recencia)).to_numpy()
        if modelo == "HGB_CLF":
            est = HistGradientBoostingClassifier(**comunes, **parametros).fit(entrenamiento[columnas], entrenamiento["etiqueta"], sample_weight=peso)
            return pd.Series(est.predict_proba(evaluado[columnas])[:, 1], index=evaluado.index)
        est = HistGradientBoostingRegressor(loss="poisson", **comunes, **parametros).fit(entrenamiento[columnas], entrenamiento["robos"], sample_weight=peso)
        return pd.Series(est.predict(evaluado[columnas]), index=evaluado.index)

    return f


def correr(g: str, claves: list[str], modelos: list[str], recencia: float | None) -> tuple[list[dict], dict, str, str]:
    v, corte, hash_dataset = preparar(g, crear_engine())
    baselines = ev.evaluar(v, g, ev.candidatos_baseline(g))
    nombres_b = tuple(baselines)
    filas = []
    for clave in claves:
        columnas = columnas_experimento(clave, g)
        for modelo in modelos:
            for parametros in REJILLAS[modelo]:
                t0 = time.perf_counter()
                r = ev.evaluar(v, g, {modelo: candidato(modelo, columnas, g, parametros, recencia)})
                regla = ev.cumple_regla({**baselines, **r}, modelo, nombres_b)
                filas.append({"experimento": clave, "modelo": modelo, "parametros": parametros, "recencia": recencia, "n_variables": len(columnas),
                              "promedio": regla["promedio_candidato"], "baseline": regla["mejor_baseline"], "promedio_baseline": regla["promedio_baseline"],
                              "meses": f"{regla['meses_ganados']}/{regla['meses']}", "cumple": regla["cumple"], "segundos": round(time.perf_counter() - t0, 1)})
                print(f"{g} {clave} {modelo} {parametros}: {regla['promedio_candidato']:.4f} vs {regla['promedio_baseline']:.4f} ({regla['mejor_baseline']}), "
                      f"meses {filas[-1]['meses']}, cumple={regla['cumple']}", flush=True)
    return filas, baselines, corte, hash_dataset


def documento(g: str, filas: list[dict], corte: str, hash_dataset: str) -> str:
    df = pd.DataFrame(filas).sort_values("promedio", ascending=False)
    lineas = [f"## {g.capitalize()}", "", f"Corte de datos {corte}; hash del dataset `{hash_dataset[:12]}`; semilla {config.SEMILLA}. Solo validación (2025); la prueba 2026 no se toca. "
              f"{len(df)} combinaciones probadas (todas aparecen).", "",
              "| Experimento | Modelo | Parámetros | Recencia (años) | Variables | Prom. Recall@K | Baseline | Prom. baseline | Meses ganados | Cumple D21 | s |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in df.itertuples():
        lineas.append(f"| {r.experimento} | {r.modelo} | `{r.parametros}` | {r.recencia or '—'} | {r.n_variables} | {r.promedio:.4f} | {r.baseline} | {r.promedio_baseline:.4f} | {r.meses} | {'sí' if r.cumple else 'no'} | {r.segundos} |")
    return "\n".join(lineas) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--granularidad", choices=config.GRANULARIDADES, required=True)
    parser.add_argument("--experimentos", default="A,C", help="claves de EXPERIMENTOS separadas por coma")
    parser.add_argument("--modelos", default="HGB_CLF,HGB_POISSON")
    parser.add_argument("--recencia", type=float, help="vida media (años) de los pesos de entrenamiento; sin él, pesos iguales")
    parser.add_argument("--salida", default="reporte_experimentos.md")
    parser.add_argument("--confirmacion", action="store_true", help="ventana de confirmación (D31): entrena 2020-2023 y valida 2024, con la misma regla D21")
    args = parser.parse_args()
    if args.confirmacion:  # ev.particion y ev.evaluar leen config en cada llamada
        config.ENTRENAMIENTO, config.VALIDACION = ("2020-01-01", "2023-12-31"), ("2024-01-01", "2024-12-31")
    filas, _, corte, hash_dataset = correr(args.granularidad, args.experimentos.split(","), args.modelos.split(","), args.recencia)
    config.REPORTES.mkdir(parents=True, exist_ok=True)
    ruta = config.REPORTES / args.salida
    ruta.write_text(f"# Experimentos SC-011\n\n" + "\n".join(f"- **{k}**: {v}" for k, v in EXPERIMENTOS.items()) + "\n\n" + documento(args.granularidad, filas, corte, hash_dataset), encoding="utf-8")
    print(f"escrito {ruta}")


if __name__ == "__main__":
    main()
