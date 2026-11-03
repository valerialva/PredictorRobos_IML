"""Reporte de los baselines en validación: docs/ml/reporte_baseline.md, un apartado por granularidad.

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
Uso: docker compose run --rm pipeline python -m pipeline.reporte
"""
import json

import pandas as pd

from . import config, corridas
from .baseline import agregar_baselines
from .db import crear_engine
from .etiqueta import etiquetar
from .evaluar import candidatos_baseline, evaluar, recall_por_mes
from .panel import construir_panel, hash_panel, leer_vista
from .variables import construir_variables, descartar_sin_historia

TITULOS = {"dia": "Día", "semana": "Semana"}
METRICAS = [f"{m}_at_{k}" for k in config.KS for m in ("recall", "precision")]
ENCABEZADO_METRICAS = " | ".join(f"{'R' if m == 'recall' else 'P'}@{k}" for k in config.KS for m in ("recall", "precision"))


def _tabla(filas: pd.DataFrame, primera: str, extra: list[str], encabezados: list[str]) -> str:
    cabeza = f"| {primera} | " + " | ".join(encabezados) + " |\n|" + "---|" * (len(encabezados) + 1)
    cuerpo = [f"| {indice} | " + " | ".join(f"{fila[c]:.3f}" if c not in ("n_positivos", "periodos_evaluados") else f"{int(fila[c])}" for c in extra + METRICAS) + " |"
              for indice, fila in filas.iterrows()]
    return "\n".join([cabeza, *cuerpo])


def seccion(granularidad: str, resultados: dict[str, dict], corte: str, hash_dataset: str) -> str:
    g = config.validar_granularidad(granularidad)
    unidad = "día" if g == "dia" else "semana"
    resumen = "\n".join(
        f"| {nombre} | " + " | ".join(f"{r['resumen'][m]:.3f}" for m in METRICAS)
        + f" | {r['f1']:.3f} | {r['umbral']:.4f} | {r['pr_auc']:.3f} | {r['resumen']['periodos_evaluados']} | {r['resumen']['periodos_excluidos_sin_positivos']} |"
        for nombre, r in resultados.items())
    partes = [
        f"## {TITULOS[g]}\n",
        f"Validación 2025 (entrenamiento 2020 a 2024; la prueba de 2026 no se toca). Corte de datos {corte}; hash del dataset `{hash_dataset[:12]}`. Semilla {config.SEMILLA}. "
        f"Cada {unidad} se promedia con el mismo peso; los empates de puntaje se miden con el valor esperado del desempate al azar (D19)."
        + (" Una semana pertenece al periodo en que cae su lunes (D20)." if g == "semana" else "") + "\n",
        "### Resumen\n",
        f"| Baseline | {ENCABEZADO_METRICAS} | F1 | Umbral | PR-AUC | {unidad.capitalize()}s evaluad{'os' if g == 'dia' else 'as'} | Excluidos sin positivos |\n|" + "---|" * (len(METRICAS) + 6) + f"\n{resumen}\n",
    ]
    if g == "semana":  # por día serían 365 filas por baseline; el día solo se resume por mes y trimestre
        partes.append("### Por semana (lunes)\n")
        for nombre, r in resultados.items():
            por_semana = r["por_periodo"].copy()
            por_semana.index = por_semana.index.strftime("%Y-%m-%d")
            partes.append(f"**{nombre}**\n\n" + _tabla(por_semana, "Semana", ["n_positivos"], ["Positivos", *ENCABEZADO_METRICAS.split(" | ")]) + "\n")
    for titulo, clave, primera in (("Por mes", "por_mes", "Mes"), ("Por trimestre", "por_trimestre", "Trimestre")):
        partes.append(f"### {titulo}\n")
        for nombre, r in resultados.items():
            partes.append(f"**{nombre}**\n\n" + _tabla(r[clave], primera, ["periodos_evaluados"], [f"{unidad.capitalize()}s", *ENCABEZADO_METRICAS.split(" | ")]) + "\n")
    return "\n".join(partes)


def documento(secciones: dict[str, str]) -> str:
    return ("# Reporte de baselines\n\nResultados de los baselines en validación con el protocolo de `protocolo_validacion.md`. "
            "Generado con `python -m pipeline.reporte`; un apartado por granularidad.\n\n" + "\n".join(secciones[g] for g in config.GRANULARIDADES))


def variables_de(registros: pd.DataFrame, granularidad: str) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """Variables con los baselines y sin las filas sin historia, el reporte del panel y el panel."""
    panel, reporte = construir_panel(registros, granularidad)
    etiquetado = etiquetar(panel, granularidad)
    variables, _ = descartar_sin_historia(agregar_baselines(construir_variables(etiquetado, granularidad), etiquetado, granularidad), granularidad)
    return variables, reporte, panel


def main() -> None:
    secciones, hashes = {}, {}
    with corridas.registrar("REPORTE") as c:
        registros = leer_vista(crear_engine())
        for g in config.GRANULARIDADES:
            panel, reporte = construir_panel(registros, g)
            etiquetado = etiquetar(panel, g)
            variables, _ = descartar_sin_historia(agregar_baselines(construir_variables(etiquetado, g), etiquetado, g), g)
            hashes[g] = hash_panel(panel)
            secciones[g] = seccion(g, evaluar(variables, g, candidatos_baseline(g)), reporte["corte"], hashes[g])
        c.update(hash_dataset=hashes["dia"], corte=reporte["corte"], resultado={"hash_dataset_por_granularidad": hashes})
    config.REPORTES.mkdir(parents=True, exist_ok=True)
    ruta = config.REPORTES / "reporte_baseline.md"
    ruta.write_text(documento(secciones), encoding="utf-8")
    print(f"escrito {ruta}")


if __name__ == "__main__":
    main()


# ---------- reporte de modelos ----------
def titulo_grupo(granularidad: str, grupo: tuple[int, int] | None = None) -> str:
    """El título de la granularidad; con un grupo de varios pasos (SC-008) agrega «grupo de a a b pasos»."""
    titulo = TITULOS[config.validar_granularidad(granularidad)]
    return titulo if grupo is None or grupo[0] == grupo[1] else f"{titulo} · grupo de {grupo[0]} a {grupo[1]} pasos"


def tabla_por_pasos(resultados: dict[str, dict]) -> str:
    """Promedio de Recall@K de cada modelo en cada paso del grupo (cuánto se degrada al alejarse del último dato)."""
    con_pasos = {n: r["por_pasos"] for n, r in resultados.items() if "por_pasos" in r}
    pasos = sorted(next(iter(con_pasos.values())))
    medias = {n: {h: sum(p[h][f"recall_at_{k}"] for k in config.KS) / len(config.KS) for h in pasos} for n, p in con_pasos.items()}
    filas = "\n".join(f"| {h} | " + " | ".join(f"{medias[n][h]:.3f}" for n in medias) + " |" for h in pasos)
    return f"| Pasos | " + " | ".join(medias) + " |\n|" + "---|" * (len(medias) + 1) + f"\n{filas}\n"


def seccion_modelos(granularidad: str, resultados: dict[str, dict], reglas: dict[str, dict], importancia: pd.DataFrame,
                    mejor: str, busqueda: dict[str, pd.DataFrame], meta: dict | None = None, grupo: tuple[int, int] | None = None) -> str:
    """Baselines y candidatos lado a lado (por K y por mes), regla D21, importancia de variables y búsqueda de hiperparámetros."""
    from .modelos import elegir_modelo  # modelos usa evaluar, no este módulo: se importa aquí para evitar un ciclo al correr main
    g = config.validar_granularidad(granularidad)
    meta = meta or {}
    por_k = "\n".join(
        f"| {nombre} | " + " | ".join(f"{r['resumen'][m]:.3f}" for m in METRICAS)
        + f" | {r['f1']:.3f} | {r['pr_auc']:.3f} | " + (f"{r['tiempo_entrenamiento_s']:.1f}" if "tiempo_entrenamiento_s" in r else "—") + " |"
        for nombre, r in resultados.items())
    mensual = pd.DataFrame({nombre: recall_por_mes(r) for nombre, r in resultados.items()})
    por_mes = "\n".join(f"| {mes} | " + " | ".join(f"{fila[n]:.3f}" for n in mensual.columns) + " |" for mes, fila in mensual.iterrows())
    regla = "\n".join(
        f"- **{n}:** {'Cumple' if r['cumple'] else 'No cumple'} la regla: promedio de Recall@K {r['promedio_candidato']:.3f} contra "
        f"{r['promedio_baseline']:.3f} del mejor baseline ({r['mejor_baseline']}), y gana en {r['meses_ganados']} de {r['meses']} meses."
        for n, r in reglas.items())
    elegido = elegir_modelo(reglas)
    veredicto = (f"**Avanza `{elegido}`.**" if elegido else "**Ningún candidato cumple: el baseline sigue como modelo oficial.**")
    tabla_importancia = "\n".join(f"| {f.variable} | {f.caida_media:.4f} | {f.caida_desv:.4f} |" for f in importancia.itertuples())
    tablas_busqueda = []
    for nombre, b in busqueda.items():
        filas = "\n".join(f"| {json.dumps(f.parametros)} | {f.promedio_recall:.4f} | {f.tiempo_entrenamiento_s:.1f} |" for f in b.itertuples())
        tablas_busqueda.append(f"**{nombre}** ({len(b)} combinaciones, la mejor primero)\n\n| Parámetros | Promedio de Recall@K | Entrenamiento (s) |\n|---|---|---|\n{filas}\n")
    return "\n".join([
        f"## {titulo_grupo(g, grupo)}\n",
        f"Validación 2025; entrenamiento 2020 a 2024 sin las filas sin historia; la prueba de 2026 no se toca. Semilla {config.SEMILLA}."
        + (f" Corte de datos {meta['corte']}; hash del dataset `{meta['hash_dataset'][:12]}`." if meta else "") + "\n",
        "### Comparación por K\n",
        f"| Modelo | {ENCABEZADO_METRICAS} | F1 | PR-AUC | Entrenamiento (s) |\n|" + "---|" * (len(METRICAS) + 4) + f"\n{por_k}\n",
        "### Comparación por mes\n",
        "Promedio de Recall@10, @20 y @50 de cada mes (la medida de D21).\n",
        f"| Mes | " + " | ".join(mensual.columns) + " |\n|" + "---|" * (len(mensual.columns) + 1) + f"\n{por_mes}\n",
        *(["### Degradación por paso\n", "Promedio de Recall@10, @20 y @50 en cada paso de muestra del grupo.\n", tabla_por_pasos(resultados)]
          if grupo is not None and grupo[0] != grupo[1] else []),
        "### Regla de selección (D21)\n", regla + "\n", veredicto + "\n",
        "### Importancia de variables (permutación en validación)\n",
        f"Para `{mejor}`, el candidato de mayor promedio: caída del promedio de Recall@K al barajar cada variable (5 repeticiones).\n",
        f"| Variable | Caída media | Desviación |\n|---|---|---|\n{tabla_importancia}\n",
        "### Búsqueda de hiperparámetros\n", "\n".join(tablas_busqueda)])


def documento_modelos(secciones: dict[str, str]) -> str:
    return ("# Reporte de modelos\n\nBaselines y candidatos (`POISSON`, `HGB` y `LOGISTICA`) en validación, con el protocolo de "
            "`protocolo_validacion.md`, la rejilla y las opciones de `plan_modelos.md` y la regla D21 de `decisiones.md`. "
            "Generado con `python -m pipeline.modelos`; un apartado por granularidad y por grupo de horizonte.\n\n" + "\n".join(secciones.values()))


# ---------- reporte final ----------
def _promedio(fila: dict) -> float:
    return sum(fila[f"recall_at_{k}"] for k in config.KS) / len(config.KS)


def seccion_final(granularidad: str, version: dict, excluidos_sin_colonia: int, registros_leidos: int, grupo: tuple[int, int] | None = None) -> str:
    """Resultados de una versión en la prueba (2026) contra el baseline y el azar, y las limitaciones. Sale de las métricas guardadas."""
    g = config.validar_granularidad(granularidad)
    prueba, validacion = version["metricas_prueba"], version["metricas_validacion"]
    nombres = list(prueba["resultados"])
    hash_dataset = version["hiperparametros"]["hash_dataset"]
    por_k = "\n".join(
        f"| {n} | " + " | ".join(f"{r['resumen'][m]:.3f}" for m in METRICAS) + f" | {r['f1']:.3f} | {r['umbral']:.4f} | {r['pr_auc']:.3f} |"
        for n, r in prueba["resultados"].items())
    comparacion = "\n".join(
        f"| {n} | {_promedio(validacion['resultados'][n]['resumen']):.3f} | {_promedio(r['resumen']):.3f} |" for n, r in prueba["resultados"].items())

    def por_periodo(clave: str, primera: str) -> str:
        etiquetas = list(next(iter(prueba["resultados"].values()))[clave])
        filas = "\n".join(f"| {e} | " + " | ".join(f"{_promedio(prueba['resultados'][n][clave][e]):.3f}" for n in nombres) + " |" for e in etiquetas)
        return f"| {primera} | " + " | ".join(nombres) + f" |\n|" + "---|" * (len(nombres) + 1) + f"\n{filas}\n"

    regla = prueba.get("regla")
    veredicto = ("El modelo oficial es el baseline: ningún candidato cumplió la regla D21 en validación." if regla is None else
                 f"Regla D21 en validación: {'cumple' if regla['cumple'] else 'no cumple'} ({regla['meses_ganados']} de {regla['meses']} meses ganados; "
                 f"promedio de Recall@K {regla['promedio_candidato']:.3f} contra {regla['promedio_baseline']:.3f} del mejor baseline).")
    limitaciones = [
        f"- **Subregistro:** los datos son denuncias a la Fiscalía; los robos que no se denuncian no aparecen, y la tasa de denuncia cambia entre colonias y con el tiempo. El índice es una prioridad relativa, no una probabilidad ni una medida del delito real.",
        f"- **Sin hora:** `fecha_hecho` solo trae el día. No se puede predecir por turno ni por hora, y el día es la unidad más fina.",
        f"- **Sin cartografía validada:** no hay polígonos validados de colonias; el mapa es de puntos y las colonias se normalizaron por nombre. {excluidos_sin_colonia:,} de {registros_leidos:,} registros "
        f"({excluidos_sin_colonia / registros_leidos * 100:.1f} %) no tienen colonia (`SIN_COLONIA`) y quedan fuera del modelo.",
        f"- **Etiqueta:** " + ("en `dia`, «la colonia tuvo al menos 1 robo» (D17): el 20 % superior no distingue colonias con tan pocos robos por día."
                             if g == "dia" else "en `semana`, el 20 % superior entre las colonias con al menos 1 robo (D16, D17)."),
        "- **Umbral de F1:** se eligió en validación con el modelo entrenado con 2020 a 2024 y se aplicó sin cambios al reentrenado con 2020 a 2025.",
        f"- **Datos hasta {version['fecha_corte_datos']}:** la Fiscalía cargó hasta esa fecha; hay 2 registros de encuesta de prueba posteriores que no se usan (D13).",
        "- **La prueba se midió una sola vez** (2026-01-01 a 2026-08-31); con ella no se eligió ni se ajustó nada.",
    ]
    if g == "semana":
        limitaciones.append("- **Semanas de frontera (D20):** la semana del 2025-12-29 es de validación e incluye 4 días de enero de 2026; la del 2024-12-30, 5 días de enero de 2025.")
    return "\n".join([
        f"## {titulo_grupo(g, grupo)}\n",
        f"Versión `{version['version']}` (id {version['id_version_modelo']}, `{version['nombre_algoritmo']}`), `es_activa` = {str(version['es_activa']).lower()}. "
        f"Entrenada con 2020 a 2025; evaluada una vez en enero a agosto de 2026. Corte de datos {version['fecha_corte_datos']}; hash del dataset `{hash_dataset[:12]}` "
        f"(completo en `hiperparametros`). Parámetros: `{json.dumps(version['hiperparametros'].get('parametros', {}))}`.\n",
        veredicto + "\n",
        "### Resultados en la prueba (2026)\n",
        f"| Modelo | {ENCABEZADO_METRICAS} | F1 | Umbral | PR-AUC |\n|" + "---|" * (len(METRICAS) + 4) + f"\n{por_k}\n",
        "Promedio de Recall@K, validación (2025) contra prueba (2026):\n",
        f"| Modelo | Validación | Prueba |\n|---|---|---|\n{comparacion}\n",
        "### Comparación por mes\n", "Promedio de Recall@10, @20 y @50.\n", por_periodo("por_mes", "Mes"),
        "### Comparación por trimestre\n", por_periodo("por_trimestre", "Trimestre"),
        "### Limitaciones\n", "\n".join(limitaciones) + "\n"])


def documento_final(secciones: dict) -> str:
    return ("# Reporte final\n\nResultado en la prueba (2026) del modelo oficial contra el baseline y el azar, tras reentrenarlo con 2020 a 2025. "
            "Generado con `python -m pipeline.predecir`; un apartado por granularidad y por grupo de horizonte.\n\n" + "\n".join(secciones.values()))
