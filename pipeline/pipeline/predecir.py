"""Predicciones: índice de riesgo 0 a 100, niveles, registro de la versión del modelo y escritura en prediccion_riesgo (D22).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES). Lee solo de v_accidentes_activos y escribe solo en
version_modelo y prediccion_riesgo (rol pipeline_ml). La versión queda con es_activa en falso: la activa un ADMIN_DATOS por la API (SC-008 L7).
Uso: docker compose run --rm pipeline python -m pipeline.predecir --granularidad dia  (se activa con POST /v1/modelos/activar)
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
from . import corridas
from . import evaluar as ev
from . import modelos
from .db import crear_engine
from .etiqueta import etiquetar
from .panel import HASH_ALGORITMO, construir_panel, hash_panel, hash_panel_v1, leer_vista
from .variables import agregar_largas, construir_variables, descartar_sin_historia

HORIZONTE = {"dia": "DIA", "semana": "SEMANA"}
ALGORITMO = {"POISSON": "POISSON_GLM", "HGB": "HIST_GRADIENT_BOOSTING", "HGB_POISSON": "HIST_GRADIENT_BOOSTING", "LOGISTICA": "REGRESION_LOGISTICA"}  # los baselines: BASELINE_PROMEDIO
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
def ampliar_panel(panel: pd.DataFrame, granularidad: str, periodos: int = 1) -> pd.DataFrame:
    """Agrega los `periodos` siguientes al último (con conteos de relleno en 0) para poder calcular sus variables.
    Ninguna variable lee el conteo de su propio periodo, así que el relleno no entra en nada."""
    paso = pd.to_timedelta(1 if config.validar_granularidad(granularidad) == "dia" else 7, unit="D")
    ultimo = panel[panel["periodo"] == panel["periodo"].max()].copy()
    for columna in ultimo.columns.drop(["id_colonia", "periodo"]):
        ultimo[columna] = 0
    return pd.concat([panel, *(ultimo.assign(periodo=panel["periodo"].max() + k * paso) for k in range(1, periodos + 1))], ignore_index=True)



def futuro_del_grupo(panel: pd.DataFrame, granularidad: str, grupo: tuple[int, int]) -> pd.DataFrame:
    """Las filas a predecir de un grupo de horizonte: para cada paso h del grupo, el periodo C + h (C = último dato) con las variables y los
    baselines de ese origen, más la columna `pasos`. Solo usa la cola del panel que alcanza para las ventanas."""
    g = config.validar_granularidad(granularidad)
    paso = pd.to_timedelta(1 if g == "dia" else 7, unit="D")
    ultimo = panel["periodo"].max()
    ampliado = ampliar_panel(panel, g, grupo[1])  # sin recortar la historia: la memoria larga (D30: 365 días, tasa histórica) la necesita toda
    partes = []
    for h in range(grupo[0], grupo[1] + 1):
        f = agregar_largas(bl.agregar_baselines(construir_variables(ampliado, g, h), ampliado, g, h), ampliado, g, h)
        partes.append(f[f["periodo"] == ultimo + h * paso].assign(pasos=h))
    return pd.concat(partes, ignore_index=True)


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
        "posicion_ranking": d["posicion"], "en_top_k": d["posicion"] <= k, "pasos": variables["pasos"].to_numpy() if "pasos" in variables else 1})


# ---------- versión y prueba una sola vez ----------
def identificador(hash_dataset: str, nombre: str, parametros: dict, granularidad: str, grupo: tuple[int, int] | None = None) -> str:
    """`version` de version_modelo (máximo 20 caracteres): depende del dataset, el modelo, sus parámetros, la semilla y, si tiene varios pasos, el grupo."""
    if grupo is None or grupo[0] == grupo[1]:  # el grupo de un paso es la versión de siempre
        base = json.dumps([hash_dataset, nombre, parametros, granularidad, config.SEMILLA], sort_keys=True, default=str)
        return f"{granularidad}-{hashlib.sha256(base.encode()).hexdigest()[:12]}"
    base = json.dumps([hash_dataset, nombre, parametros, granularidad, config.SEMILLA, list(grupo)], sort_keys=True, default=str)
    return f"{granularidad}{grupo[0]}-{grupo[1]}-{hashlib.sha256(base.encode()).hexdigest()[:8]}"


def verificar_modelo_decidido(oficial: dict, decidido: dict | None) -> None:
    """R17: contra 2026 solo se mide el modelo que se decidió en validación (oficial_<g>.json); no se elige con la prueba."""
    if decidido is not None and (oficial["modelo"], oficial.get("parametros", {})) != (decidido["modelo"], decidido.get("parametros", {})):
        raise ValueError(f"La prueba de 2026 solo se mide para el modelo decidido en validación ({decidido['modelo']} {decidido.get('parametros', {})}); "
                         f"no se mide {oficial['modelo']} {oficial.get('parametros', {})}. Para cambiarlo, repite la decisión con pipeline.modelos.")


def verificar_oficial(oficial: dict, hash_dataset: str) -> bool:
    """R19: la decisión de `pipeline.modelos` solo vale para los datos con que se tomó. True si coincide, False si la decisión no guardó hash
    (archivo anterior: no hay con qué comparar), ValueError si el hash difiere."""
    if "hash_dataset" not in oficial:
        return False
    if oficial["hash_dataset"] != hash_dataset:
        raise ValueError("La decisión de oficial_<granularidad>.json se tomó con otros datos; vuelve a correr pipeline.modelos antes de pipeline.predecir.")
    return True


def necesita_evaluar_prueba(version_existente: dict | None) -> bool:
    """La prueba se mide una sola vez: una versión que ya guardó sus métricas de prueba no se vuelve a evaluar."""
    return version_existente is None or version_existente.get("metricas_prueba") is None


# ---------- base de datos (las funciones reciben la conexión y no confirman: confirma quien las llama) ----------
TIPOS = {"periodo_eval_inicio": "date", "periodo_eval_fin": "date", "fecha_corte_datos": "date", "variables_usadas": "jsonb",
         "hiperparametros": "jsonb", "metricas_validacion": "jsonb", "metricas_prueba": "jsonb"}


# Las únicas columnas que `registrar_version` escribe: las llaves de `fila` se interpolan en el INSERT, así que se validan contra esta lista (R20).
COLUMNAS_VERSION = frozenset({
    "nombre_algoritmo", "version", "version_dataset", "variables_usadas", "hiperparametros", "periodo_eval_inicio", "periodo_eval_fin", "k_evaluacion",
    "recall_at_k", "precision_at_k", "f1_score", "pr_auc", "supera_baseline", "fecha_corte_datos", "metricas_validacion", "metricas_prueba", "granularidad", "horizonte_min", "horizonte_max"})


def leer_version(conexion: Connection, nombre_algoritmo: str, version: str) -> dict | None:
    fila = conexion.execute(text("SELECT * FROM version_modelo WHERE nombre_algoritmo = :n AND version = :v"),
                            {"n": nombre_algoritmo, "v": version}).first()
    return dict(fila._mapping) if fila else None


def registrar_version(conexion: Connection, fila: dict) -> tuple[int, bool]:
    """Inserta la versión de modelo (es_activa en falso) o devuelve la que ya existe. Devuelve (id, creada)."""
    if extra := set(fila) - COLUMNAS_VERSION:
        raise ValueError(f"columnas no permitidas en version_modelo: {sorted(extra)}")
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
        INSERT INTO prediccion_riesgo (id_version_modelo, id_colonia, fecha_objetivo, horizonte, pasos, score_riesgo, puntaje, nivel_prioridad, posicion_ranking, en_top_k)
        VALUES (:id_version_modelo, :id_colonia, :fecha_objetivo, :horizonte, :pasos, :score_riesgo, :puntaje, :nivel_prioridad, :posicion_ranking, :en_top_k)
        ON CONFLICT (id_version_modelo, id_colonia, fecha_objetivo, horizonte, pasos) DO UPDATE SET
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


def _candidato(nombre: str, granularidad: str, parametros: dict, registro: dict, con_pasos: bool = False) -> ev.Candidato:
    if nombre in COLUMNA_BASELINE:  # un baseline no se entrena: su puntaje ya viene en una columna
        return lambda entrenamiento, evaluado: evaluado[COLUMNA_BASELINE[nombre]]
    return modelos.candidato(nombre, granularidad, parametros, registro, con_pasos)


def ejecutar(conexion: Connection, panel: pd.DataFrame, granularidad: str, oficial: dict, corte: str, directorio, decidido: dict | None = None,
             grupo: tuple[int, int] | None = None) -> dict:
    """Reentrena el modelo oficial con 2020 a 2025, lo mide una vez en 2026 contra el baseline y el azar, registra la versión
    (es_activa en falso) y escribe las predicciones de la prueba y del periodo siguiente. Repetirla con el mismo dataset,
    modelo y parámetros reutiliza la versión, no vuelve a medir la prueba y deja las mismas filas. La llave es la versión: también
    reconoce las registradas con el hash anterior (R16). Con `decidido` (oficial_<g>.json), solo mide la prueba de ese modelo (R17).
    Con `grupo` de varios pasos (SC-008, D25) es el modelo directo de ese grupo: se entrena y mide con sus pasos de muestra y predice, para cada
    paso h, el periodo C + h (C = último dato); el grupo de un paso es lo de siempre.
    No confirma la transacción."""
    g = config.validar_granularidad(granularidad)
    grupo = grupo or (1, 1)
    varios = grupo[0] != grupo[1]
    nombre, parametros = oficial["modelo"], oficial.get("parametros", {})
    hash_dataset = hash_panel(panel)
    version = identificador(hash_dataset, nombre, parametros, g, grupo)
    algoritmo = "BASELINE_PROMEDIO" if nombre in COLUMNA_BASELINE else ALGORITMO[nombre]
    if varios:
        variables, futuro = modelos.variables_del_grupo(panel, g, grupo), futuro_del_grupo(panel, g, grupo)
    else:
        ampliado = ampliar_panel(panel, g)
        variables = descartar_sin_historia(agregar_largas(bl.agregar_baselines(construir_variables(panel, g), panel, g), panel, g), g)[0]
        futuro = agregar_largas(bl.agregar_baselines(construir_variables(ampliado, g), ampliado, g), ampliado, g)
        futuro = futuro[futuro["periodo"].isin(periodos_a_predecir(ampliado, g))]
    futuro = ev.en_universo(futuro, variables, config.VALIDACION[1])  # R18 (D24): el universo del entrenamiento final; las colonias nuevas no entran
    existente = leer_version(conexion, algoritmo, version)
    if existente is None and not varios:  # R16: versiones registradas con el hash anterior (panel etiquetado, sin nombres de columna), p. ej. la 34 y la 35
        anterior = identificador(hash_panel_v1(panel), nombre, parametros, g)
        existente = leer_version(conexion, algoritmo, anterior)
        version = anterior if existente else version
    final: dict = {}

    if necesita_evaluar_prueba(existente):
        verificar_modelo_decidido(oficial, decidido)
        baselines = ev.candidatos_baseline(g)
        candidatos_val = dict(baselines) | ({} if nombre in baselines else {nombre: _candidato(nombre, g, parametros, {}, varios)})
        val = ev.evaluar(variables, g, candidatos_val)
        mejor_baseline = max((b for b in baselines if b != "ALEATORIO"), key=lambda b: ev.promedio_recall(val[b]))
        regla = None if nombre in COLUMNA_BASELINE else ev.cumple_regla(val, nombre, tuple(baselines))
        elegidos = {nombre, mejor_baseline, "ALEATORIO"}
        candidatos_prueba = {n: (_candidato(n, g, parametros, final, varios) if n == nombre else baselines[n]) for n in elegidos}
        prueba = ev.evaluar_prueba(variables, g, candidatos_prueba, {n: val[n]["umbral"] for n in elegidos}, confirmado=True)
        k = config.KS[1]
        fila = {"nombre_algoritmo": algoritmo, "version": version, "version_dataset": hash_dataset, "variables_usadas": modelos.columnas_modelo(g, varios),
                "hiperparametros": {"parametros": parametros, "semilla": config.SEMILLA, "hash_dataset": hash_dataset, "hash_algoritmo": HASH_ALGORITMO,
                                    "periodo_entrenamiento": list(final.get("periodo_entrenamiento", [])),
                                    "tiempo_entrenamiento_s": final.get("tiempo_entrenamiento_s")},
                "periodo_eval_inicio": config.PRUEBA_INICIO, "periodo_eval_fin": str(corte), "k_evaluacion": k,
                "recall_at_k": float(prueba[nombre]["resumen"][f"recall_at_{k}"]), "precision_at_k": float(prueba[nombre]["resumen"][f"precision_at_{k}"]),
                "f1_score": float(prueba[nombre]["f1"]), "pr_auc": float(prueba[nombre]["pr_auc"]),
                "supera_baseline": regla["cumple"] if regla else None, "fecha_corte_datos": str(corte),
                "metricas_validacion": {"modelo": nombre, "mejor_baseline": mejor_baseline, "regla": regla, "resultados": _a_json({n: val[n] for n in elegidos})},
                "metricas_prueba": {"modelo": nombre, "mejor_baseline": mejor_baseline, "regla": regla, "resultados": _a_json(prueba)},
                "granularidad": HORIZONTE[g], **({"horizonte_min": grupo[0], "horizonte_max": grupo[1]} if varios else {})}
        id_version, creada = registrar_version(conexion, fila)
        puntaje = futuro[COLUMNA_BASELINE[nombre]] if nombre in COLUMNA_BASELINE else final["predecir"](futuro)
    else:  # ya existe y ya se midió: se reutiliza; el modelo se vuelve a entrenar solo para puntuar el periodo siguiente
        id_version, creada = existente["id_version_modelo"], False
        etiquetas = ev.particion(variables["periodo"], g)
        entrenamiento = ev.en_universo(variables[etiquetas.isin(["entrenamiento", "validacion"])], variables, config.VALIDACION[1]).dropna(subset=modelos.columnas_modelo(g, varios))
        puntaje = _candidato(nombre, g, parametros, final, varios)(entrenamiento, futuro)
        puntaje = pd.Series(np.asarray(puntaje), index=futuro.index)

    if "estimador" in final:
        directorio.mkdir(parents=True, exist_ok=True)
        ruta = modelos.ruta_artefacto(directorio, g, nombre, hash_dataset, parametros, grupo)
        joblib.dump(final["estimador"], ruta)
        ruta.with_suffix(".json").write_text(json.dumps({"version": version, "hash_dataset": hash_dataset, "parametros": parametros,
                                                         "columnas": final["columnas"], "semilla": config.SEMILLA, "grupo": list(grupo)}, indent=2), encoding="utf-8")
    tabla = tabla_predicciones(futuro, puntaje, g, id_version)
    guardar_predicciones(conexion, tabla)
    return {"id_version_modelo": id_version, "version": version, "nombre_algoritmo": algoritmo, "creada": creada, "filas": len(tabla), "hash_dataset": hash_dataset, "grupo": f"{grupo[0]}-{grupo[1]}"}


def resumen_corrida(resultados: list[dict]) -> dict:
    """Lo que `corrida_pipeline.resultado` guarda de una corrida de `predecir` (una versión por grupo de horizonte): `versiones` son las que
    `POST /v1/modelos/activar` activa juntas."""
    return {"versiones": [r["id_version_modelo"] for r in resultados],
            "grupos": [{k: r[k] for k in ("grupo", "version", "nombre_algoritmo", "creada", "filas")} for r in resultados]}


def main() -> None:
    from . import reporte  # reporte usa `elegir_modelo` de modelos: se importa aquí para no mezclar las dependencias al cargar el módulo
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--granularidad", choices=(*config.GRANULARIDADES, "ambas"), default="ambas")
    parser.add_argument("--grupo", help="solo este grupo de pasos, p. ej. 2-7 (el reporte se escribe como parcial)")
    parser.add_argument("--hasta", help="último día con datos (YYYY-MM-DD); por defecto, el corte automático")
    parser.add_argument("--modelo", help="nombre del modelo oficial; por defecto, el de artefactos/oficial_<granularidad>[_<grupo>].json")
    parser.add_argument("--parametros", default="{}", help="parámetros del modelo como JSON (solo con --modelo)")
    args = parser.parse_args()
    granularidades = config.GRANULARIDADES if args.granularidad == "ambas" else (args.granularidad,)
    registros, engine, secciones = leer_vista(crear_engine()), crear_engine(), {}
    for g in granularidades:
        panel, rep = construir_panel(registros, g, args.hasta)
        etiquetado, hash_dataset = etiquetar(panel, g), hash_panel(panel)
        grupos = [gr for gr in config.GRUPOS_HORIZONTE[g] if not args.grupo or args.grupo == f"{gr[0]}-{gr[1]}"]
        if not grupos:
            raise SystemExit(f"No hay un grupo {args.grupo} en {g}: usa uno de {[f'{a}-{b}' for a, b in config.GRUPOS_HORIZONTE[g]]}.")
        decididos = {}
        for grupo in grupos:
            try:
                decididos[grupo] = modelos.leer_oficial(g, grupo=grupo)
            except FileNotFoundError:
                raise SystemExit(f"Falta la decisión de {g} {grupo[0]}-{grupo[1]} (artefactos/oficial_{g}{modelos._sufijo(grupo)}.json): corre pipeline.modelos antes de pipeline.predecir.")
            if not verificar_oficial(decididos[grupo], hash_dataset):
                print(f"aviso: la decisión de {g} {grupo[0]}-{grupo[1]} no guardó el hash del dataset (archivo anterior); vuelve a correr pipeline.modelos para fijarlo", flush=True)
        resultados, versiones = [], {}
        with corridas.registrar("PREDECIR", g, parametros={"modelo": args.modelo, "parametros": json.loads(args.parametros), "hasta": args.hasta,
                                                           "grupos": [f"{a}-{b}" for a, b in grupos]}) as c:
            with engine.begin() as conexion:  # una transacción por granularidad: todos los grupos o ninguno
                for grupo in grupos:
                    oficial = {"modelo": args.modelo, "parametros": json.loads(args.parametros)} if args.modelo else decididos[grupo]
                    r = ejecutar(conexion, etiquetado, g, oficial, rep["corte"], config.ARTEFACTOS, decididos[grupo], grupo)
                    resultados.append(r)
                    versiones[grupo] = leer_version(conexion, r["nombre_algoritmo"], r["version"])
                    print(f"{g} {r['grupo']}: {oficial['modelo']} -> versión {r['version']} (id {r['id_version_modelo']}, {'nueva' if r['creada'] else 'reutilizada'}); "
                          f"{r['filas']} predicciones; es_activa en falso", flush=True)
            c.update(hash_dataset=hash_dataset, hash_algoritmo=HASH_ALGORITMO, corte=rep["corte"], resultado=resumen_corrida(resultados))
        for grupo in grupos:
            secciones[(g, grupo)] = reporte.seccion_final(g, versiones[grupo], rep["excluidos_sin_colonia"], rep["registros_leidos"], grupo)
    config.REPORTES.mkdir(parents=True, exist_ok=True)
    ruta = config.REPORTES / ("reporte_final_parcial.md" if args.grupo or args.granularidad != "ambas" else "reporte_final.md")
    ruta.write_text(reporte.documento_final(secciones), encoding="utf-8")
    print(f"escrito {ruta}")


if __name__ == "__main__":
    main()
