"""Predicciones: índice de riesgo 0 a 100, niveles, registro de la versión del modelo y escritura en prediccion_riesgo (D22).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES). Lee solo de v_accidentes_activos y escribe solo en
version_modelo y prediccion_riesgo (rol pipeline_ml). La versión queda con es_activa en falso: se activa con `pipeline.activar`.
Uso: docker compose run --rm pipeline python -m pipeline.predecir --granularidad dia
"""
import argparse
import hashlib
import json

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Connection

from . import baseline as bl
from . import config
from . import evaluar as ev
from . import modelos
from .db import crear_engine
from .etiqueta import etiquetar
from .panel import construir_panel, hash_panel, leer_vista
from .variables import construir_variables, descartar_sin_historia

HORIZONTE = {"dia": "DIA", "semana": "SEMANA"}
ALGORITMO = {"POISSON": "POISSON_GLM", "HGB": "HIST_GRADIENT_BOOSTING", "LOGISTICA": "REGRESION_LOGISTICA"}  # los baselines: BASELINE_PROMEDIO
COLUMNA_BASELINE = {"MEDIA_MOVIL": "baseline_media_movil", "MEDIA_MOVIL_4": "baseline_media_movil", "MEDIA_MOVIL_8": "baseline_media_movil_8",
                    "MISMO_DIA_SEMANA": "baseline_mismo_dia", "ALEATORIO": "baseline_aleatorio"}


# ---------- índice y niveles ----------
def indice_riesgo(puntajes: pd.Series) -> pd.Series:
    """Índice 0 a 100: piso de 100 * (colonias con puntaje menor) / (N - 1). Los empatados reciben el índice más bajo del grupo."""
    valores = puntajes.to_numpy()
    menores = np.searchsorted(np.sort(valores), valores, side="left")
    return pd.Series((100 * menores) // max(len(valores) - 1, 1), index=puntajes.index, dtype="int64")


def indices_por_periodo(datos: pd.DataFrame) -> pd.Series:
    """El índice de cada fila entre las colonias de su propio periodo. `datos`: periodo y puntaje."""
    return datos.groupby("periodo")["puntaje"].transform(indice_riesgo).astype("int64")


def nivel_prioridad(indice: int) -> str:
    """Niveles del plan: Bajo menos de 30, Moderado 30 a 55, Alto 56 a 70, Muy alto más de 70."""
    return "BAJO" if indice < 30 else "MODERADO" if indice < 56 else "ALTO" if indice < 71 else "MUY_ALTO"


# ---------- el periodo siguiente a los datos ----------
def ampliar_panel(panel: pd.DataFrame, granularidad: str) -> pd.DataFrame:
    """Agrega el periodo siguiente al último (con conteos de relleno en 0) para poder calcular sus variables.
    Ninguna variable lee el conteo de su propio periodo, así que el relleno no entra en nada."""
    paso = pd.to_timedelta(1 if config.validar_granularidad(granularidad) == "dia" else 7, unit="D")
    ultimo = panel[panel["periodo"] == panel["periodo"].max()].copy()
    for columna in ultimo.columns.drop(["id_colonia", "periodo"]):
        ultimo[columna] = 0
    return pd.concat([panel, ultimo.assign(periodo=panel["periodo"].max() + paso)], ignore_index=True)


def periodos_a_predecir(panel_ampliado: pd.DataFrame, granularidad: str) -> list[pd.Timestamp]:
    """Los periodos de la prueba y el siguiente al último con datos."""
    unicos = pd.Series(sorted(panel_ampliado["periodo"].unique()))
    de_prueba = unicos[ev.particion(unicos, granularidad) == "prueba"]
    return sorted(set(map(pd.Timestamp, de_prueba)) | {pd.Timestamp(unicos.iloc[-1])})


def tabla_predicciones(variables: pd.DataFrame, puntaje: pd.Series, granularidad: str, id_version: int, k: int = config.K_TOP) -> pd.DataFrame:
    """Una fila por colonia y periodo con el índice, el nivel, la posición del ranking (desempate al azar con semilla fija) y `en_top_k`."""
    d = variables[["periodo", "id_colonia"]].assign(puntaje=puntaje.to_numpy())
    d["score_riesgo"] = indices_por_periodo(d)
    posicion = ev.ranking(d, granularidad)[["periodo", "id_colonia", "posicion"]]
    d = d.merge(posicion, on=["periodo", "id_colonia"], how="left")  # conserva el orden de entrada
    return pd.DataFrame({
        "id_version_modelo": id_version, "id_colonia": d["id_colonia"], "fecha_objetivo": d["periodo"], "horizonte": HORIZONTE[granularidad],
        "score_riesgo": d["score_riesgo"], "puntaje": d["puntaje"], "nivel_prioridad": d["score_riesgo"].map(nivel_prioridad),
        "posicion_ranking": d["posicion"], "en_top_k": d["posicion"] <= k})


# ---------- versión y prueba una sola vez ----------
def identificador(hash_dataset: str, nombre: str, parametros: dict, granularidad: str) -> str:
    """`version` de version_modelo (máximo 20 caracteres): depende del dataset, el modelo, sus parámetros y la semilla."""
    base = json.dumps([hash_dataset, nombre, parametros, granularidad, config.SEMILLA], sort_keys=True, default=str)
    return f"{granularidad}-{hashlib.sha256(base.encode()).hexdigest()[:12]}"


def necesita_evaluar_prueba(version_existente: dict | None) -> bool:
    """La prueba se mide una sola vez: una versión que ya guardó sus métricas de prueba no se vuelve a evaluar."""
    return version_existente is None or version_existente.get("metricas_prueba") is None


# ---------- base de datos (las funciones reciben la conexión y no confirman: confirma quien las llama) ----------
TIPOS = {"periodo_eval_inicio": "date", "periodo_eval_fin": "date", "fecha_corte_datos": "date", "variables_usadas": "jsonb",
         "hiperparametros": "jsonb", "metricas_validacion": "jsonb", "metricas_prueba": "jsonb"}


def leer_version(conexion: Connection, nombre_algoritmo: str, version: str) -> dict | None:
    fila = conexion.execute(text("SELECT * FROM version_modelo WHERE nombre_algoritmo = :n AND version = :v"),
                            {"n": nombre_algoritmo, "v": version}).first()
    return dict(fila._mapping) if fila else None


def registrar_version(conexion: Connection, fila: dict) -> tuple[int, bool]:
    """Inserta la versión de modelo (es_activa en falso) o devuelve la que ya existe. Devuelve (id, creada)."""
    existente = leer_version(conexion, fila["nombre_algoritmo"], fila["version"])
    if existente:
        return existente["id_version_modelo"], False
    valores = {c: (json.dumps(v) if TIPOS.get(c) == "jsonb" else v) for c, v in fila.items()}
    marcadores = ", ".join(f"CAST(:{c} AS {TIPOS[c]})" if c in TIPOS else f":{c}" for c in fila)
    id_nuevo = conexion.execute(text(f"INSERT INTO version_modelo ({', '.join(fila)}) VALUES ({marcadores}) RETURNING id_version_modelo"), valores).scalar_one()
    return id_nuevo, True


def guardar_predicciones(conexion: Connection, tabla: pd.DataFrame, lote: int = 5000) -> None:
    """Escribe las predicciones; repetir la corrida actualiza las mismas filas (única por versión, colonia, fecha y horizonte)."""
    registros = tabla.assign(fecha_objetivo=tabla["fecha_objetivo"].dt.date).astype(object).to_dict("records")
    sentencia = text("""
        INSERT INTO prediccion_riesgo (id_version_modelo, id_colonia, fecha_objetivo, horizonte, score_riesgo, puntaje, nivel_prioridad, posicion_ranking, en_top_k)
        VALUES (:id_version_modelo, :id_colonia, :fecha_objetivo, :horizonte, :score_riesgo, :puntaje, :nivel_prioridad, :posicion_ranking, :en_top_k)
        ON CONFLICT (id_version_modelo, id_colonia, fecha_objetivo, horizonte) DO UPDATE SET
            score_riesgo = EXCLUDED.score_riesgo, puntaje = EXCLUDED.puntaje, nivel_prioridad = EXCLUDED.nivel_prioridad,
            posicion_ranking = EXCLUDED.posicion_ranking, en_top_k = EXCLUDED.en_top_k, generada_en = now()""")
    for i in range(0, len(registros), lote):
        conexion.execute(sentencia, registros[i:i + lote])


# ---------- una corrida completa ----------
def _a_json(resultados: dict[str, dict]) -> dict:
    """Los resultados de `evaluar` como JSON: el resumen, F1, umbral, PR-AUC y las tablas por mes y por trimestre."""
    def tabla(df: pd.DataFrame) -> dict:
        return {str(i): {c: float(v) for c, v in fila.items()} for i, fila in df.iterrows()}
    return {n: {"resumen": {k: float(v) for k, v in r["resumen"].items()}, "f1": float(r["f1"]), "umbral": float(r["umbral"]),
                "pr_auc": float(r["pr_auc"]), "por_mes": tabla(r["por_mes"]), "por_trimestre": tabla(r["por_trimestre"])} for n, r in resultados.items()}


def _candidato(nombre: str, granularidad: str, parametros: dict, registro: dict) -> ev.Candidato:
    if nombre in COLUMNA_BASELINE:  # un baseline no se entrena: su puntaje ya viene en una columna
        return lambda entrenamiento, evaluado: evaluado[COLUMNA_BASELINE[nombre]]
    return modelos.candidato(nombre, granularidad, parametros, registro)


def ejecutar(conexion: Connection, panel: pd.DataFrame, granularidad: str, oficial: dict, corte: str, directorio) -> dict:
    """Reentrena el modelo oficial con 2020 a 2025, lo mide una vez en 2026 contra el baseline y el azar, registra la versión
    (es_activa en falso) y escribe las predicciones de la prueba y del periodo siguiente. Repetirla con el mismo dataset,
    modelo y parámetros reutiliza la versión, no vuelve a medir la prueba y deja las mismas filas. No confirma la transacción."""
    g = config.validar_granularidad(granularidad)
    nombre, parametros = oficial["modelo"], oficial.get("parametros", {})
    hash_dataset = hash_panel(panel)
    version = identificador(hash_dataset, nombre, parametros, g)
    algoritmo = "BASELINE_PROMEDIO" if nombre in COLUMNA_BASELINE else ALGORITMO[nombre]
    ampliado = ampliar_panel(panel, g)
    variables = descartar_sin_historia(bl.agregar_baselines(construir_variables(panel, g), panel, g), g)[0]
    futuro = bl.agregar_baselines(construir_variables(ampliado, g), ampliado, g)
    futuro = futuro[futuro["periodo"].isin(periodos_a_predecir(ampliado, g))]
    existente = leer_version(conexion, algoritmo, version)
    final: dict = {}

    if necesita_evaluar_prueba(existente):
        baselines = ev.candidatos_baseline(g)
        candidatos_val = dict(baselines) | ({} if nombre in baselines else {nombre: _candidato(nombre, g, parametros, {})})
        val = ev.evaluar(variables, g, candidatos_val)
        mejor_baseline = max((b for b in baselines if b != "ALEATORIO"), key=lambda b: ev.promedio_recall(val[b]))
        regla = None if nombre in COLUMNA_BASELINE else ev.cumple_regla(val, nombre, tuple(baselines))
        elegidos = {nombre, mejor_baseline, "ALEATORIO"}
        candidatos_prueba = {n: (_candidato(n, g, parametros, final) if n == nombre else baselines[n]) for n in elegidos}
        prueba = ev.evaluar_prueba(variables, g, candidatos_prueba, {n: val[n]["umbral"] for n in elegidos}, confirmado=True)
        k = config.KS[1]
        fila = {"nombre_algoritmo": algoritmo, "version": version, "version_dataset": hash_dataset[:30], "variables_usadas": modelos.columnas_modelo(g),
                "hiperparametros": {"parametros": parametros, "semilla": config.SEMILLA, "hash_dataset": hash_dataset,
                                    "periodo_entrenamiento": list(final.get("periodo_entrenamiento", [])),
                                    "tiempo_entrenamiento_s": final.get("tiempo_entrenamiento_s")},
                "periodo_eval_inicio": config.PRUEBA[0], "periodo_eval_fin": config.PRUEBA[1], "k_evaluacion": k,
                "recall_at_k": float(prueba[nombre]["resumen"][f"recall_at_{k}"]), "precision_at_k": float(prueba[nombre]["resumen"][f"precision_at_{k}"]),
                "f1_score": float(prueba[nombre]["f1"]), "pr_auc": float(prueba[nombre]["pr_auc"]),
                "supera_baseline": regla["cumple"] if regla else None, "fecha_corte_datos": str(corte),
                "metricas_validacion": {"modelo": nombre, "mejor_baseline": mejor_baseline, "regla": regla, "resultados": _a_json({n: val[n] for n in elegidos})},
                "metricas_prueba": {"modelo": nombre, "mejor_baseline": mejor_baseline, "regla": regla, "resultados": _a_json(prueba)},
                "granularidad": HORIZONTE[g]}
        id_version, creada = registrar_version(conexion, fila)
        puntaje = futuro[COLUMNA_BASELINE[nombre]] if nombre in COLUMNA_BASELINE else final["predecir"](futuro)
    else:  # ya existe y ya se midió: se reutiliza; el modelo se vuelve a entrenar solo para puntuar el periodo siguiente
        id_version, creada = existente["id_version_modelo"], False
        etiquetas = ev.particion(variables["periodo"], g)
        entrenamiento = variables[etiquetas.isin(["entrenamiento", "validacion"])].dropna(subset=modelos.columnas_modelo(g))
        puntaje = _candidato(nombre, g, parametros, final)(entrenamiento, futuro)
        puntaje = pd.Series(np.asarray(puntaje), index=futuro.index)

    if "estimador" in final:
        directorio.mkdir(parents=True, exist_ok=True)
        base = directorio / f"{g}_{nombre}_{hash_dataset[:12]}"
        joblib.dump(final["estimador"], base.with_suffix(".joblib"))
        base.with_suffix(".json").write_text(json.dumps({"version": version, "hash_dataset": hash_dataset, "parametros": parametros,
                                                         "columnas": final["columnas"], "semilla": config.SEMILLA}, indent=2), encoding="utf-8")
    tabla = tabla_predicciones(futuro, puntaje, g, id_version)
    guardar_predicciones(conexion, tabla)
    return {"id_version_modelo": id_version, "version": version, "nombre_algoritmo": algoritmo, "creada": creada, "filas": len(tabla), "hash_dataset": hash_dataset}


def main() -> None:
    from . import reporte  # reporte usa `elegir_modelo` de modelos: se importa aquí para no mezclar las dependencias al cargar el módulo
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--granularidad", choices=(*config.GRANULARIDADES, "ambas"), default="ambas")
    parser.add_argument("--hasta", help="último día con datos (YYYY-MM-DD); por defecto, el corte automático")
    parser.add_argument("--modelo", help="nombre del modelo oficial; por defecto, el de artefactos/oficial_<granularidad>.json")
    parser.add_argument("--parametros", default="{}", help="parámetros del modelo como JSON (solo con --modelo)")
    args = parser.parse_args()
    granularidades = config.GRANULARIDADES if args.granularidad == "ambas" else (args.granularidad,)
    registros, engine, secciones = leer_vista(crear_engine()), crear_engine(), {}
    for g in granularidades:
        panel, rep = construir_panel(registros, g, args.hasta)
        oficial = {"modelo": args.modelo, "parametros": json.loads(args.parametros)} if args.modelo else modelos.leer_oficial(g)
        with engine.begin() as conexion:  # una transacción por granularidad: o queda todo o no queda nada
            r = ejecutar(conexion, etiquetar(panel, g), g, oficial, rep["corte"], config.ARTEFACTOS)
            version = leer_version(conexion, r["nombre_algoritmo"], r["version"])
        secciones[g] = reporte.seccion_final(g, version, rep["excluidos_sin_colonia"], rep["registros_leidos"])
        print(f"{g}: {oficial['modelo']} -> versión {r['version']} (id {r['id_version_modelo']}, {'nueva' if r['creada'] else 'reutilizada'}); "
              f"{r['filas']} predicciones; es_activa en falso", flush=True)
    config.REPORTES.mkdir(parents=True, exist_ok=True)
    ruta = config.REPORTES / "reporte_final.md"
    ruta.write_text(reporte.documento_final(secciones), encoding="utf-8")
    print(f"escrito {ruta}")


if __name__ == "__main__":
    main()
