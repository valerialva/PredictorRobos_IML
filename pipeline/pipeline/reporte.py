"""Reporte de los baselines en validación: docs/ml/reporte_baseline.md, un apartado por granularidad.

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
Uso: docker compose run --rm pipeline python -m pipeline.reporte
"""
import pandas as pd

from . import config
from .baseline import agregar_baselines
from .db import crear_engine
from .etiqueta import etiquetar
from .evaluar import candidatos_baseline, evaluar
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
        f"Validación 2025 (entrenamiento 2020 a 2024; la prueba de 2026 no se toca). Corte de datos {corte}; hash del dataset `{hash_dataset[:12]}`. "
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


def main() -> None:
    registros = leer_vista(crear_engine())
    secciones = {}
    for g in config.GRANULARIDADES:
        panel, reporte = construir_panel(registros, g)
        etiquetado = etiquetar(panel, g)
        variables, _ = descartar_sin_historia(agregar_baselines(construir_variables(etiquetado, g), etiquetado, g), g)
        secciones[g] = seccion(g, evaluar(variables, g, candidatos_baseline(g)), reporte["corte"], hash_panel(panel))
    config.REPORTES.mkdir(parents=True, exist_ok=True)
    ruta = config.REPORTES / "reporte_baseline.md"
    ruta.write_text(documento(secciones), encoding="utf-8")
    print(f"escrito {ruta}")


if __name__ == "__main__":
    main()
