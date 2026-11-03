"""Diagnóstico de dispersión: cuántos robos hay por periodo, cuántas filas son cero y cuántos positivos deja la etiqueta.

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES): un apartado por granularidad en
docs/ml/diagnostico_dispersion.md.
Uso: docker compose run --rm pipeline python -m pipeline.diagnostico
"""
import argparse

import pandas as pd

from . import config
from . import corridas
from .db import crear_engine
from .etiqueta import cortes, etiquetar
from .panel import construir_panel, hash_panel, leer_vista

TITULOS = {"dia": "Día", "semana": "Semana (ISO, de lunes a domingo)"}
UNIDAD = {"dia": "día", "semana": "semana"}
DEL = {"dia": "del día", "semana": "de la semana"}


def dispersion(panel: pd.DataFrame, granularidad: str, percentil: int = config.UMBRAL_PERCENTIL) -> dict:
    etiquetado = etiquetar(panel, granularidad, percentil)
    por_periodo = etiquetado.assign(con_robo=etiquetado["robos"] > 0).groupby("periodo")[["robos", "con_robo", "etiqueta"]].sum()
    corte = cortes(panel, granularidad, percentil).reindex(por_periodo.index, fill_value=0)  # sin robos: sin corte
    aplicado = corte >= 2  # con corte 1 todas las colonias con robo son positivas: el 20 % no deja a nadie fuera
    anios = aplicado.groupby(aplicado.index.year).agg(["sum", "count"])
    return {
        "filas": len(panel),
        "colonias": int(panel["id_colonia"].nunique()),
        "periodos": len(por_periodo),
        "robos_promedio_ciudad": float(por_periodo["robos"].mean()),
        "robos_mediana_ciudad": float(por_periodo["robos"].median()),
        "colonias_con_robo_promedio": float(por_periodo["con_robo"].mean()),
        "colonias_con_robo_mediana": float(por_periodo["con_robo"].median()),
        "pct_filas_cero": float((panel["robos"] == 0).mean() * 100),
        "positivos_promedio_por_periodo": float(por_periodo["etiqueta"].mean()),
        "tasa_positivos": float(etiquetado["etiqueta"].mean() * 100),
        "tasa_positivos_por_anio": {int(a): float(t * 100) for a, t in etiquetado.groupby(etiquetado["periodo"].dt.year)["etiqueta"].mean().items()},
        "periodos_con_corte_aplicado": int(aplicado.sum()),
        "pct_periodos_con_corte_aplicado": float(aplicado.mean() * 100),
        "corte_aplicado_por_anio": {int(a): {"aplicados": int(f["sum"]), "periodos": int(f["count"])} for a, f in anios.iterrows()},
        "corte_maximo": int(corte.max()),
    }


def seccion(granularidad: str, d: dict, corte_datos: str, hash_dataset: str) -> str:
    u = UNIDAD[granularidad]
    es_dia = granularidad == "dia"
    por_anio = "\n".join(
        f"| {a} | {d['tasa_positivos_por_anio'][a]:.2f} % |" + (f" {c['aplicados']} de {c['periodos']} |" if not es_dia else "")
        for a, c in d["corte_aplicado_por_anio"].items())
    regla = "al menos 1 robo; D17" if es_dia else "20 % superior entre las colonias con robo; D16"
    fila_corte = (f"| {u.capitalize()}s en que el corte del 20 % realmente se aplica | {d['periodos_con_corte_aplicado']} de {d['periodos']} ({d['pct_periodos_con_corte_aplicado']:.1f} %) |"
                  if not es_dia else "| Corte del 20 % | No aplica: la etiqueta diaria es «al menos 1 robo» |")
    encabezado_anio = "| Año | Tasa de positivos |\n|---|---|" if es_dia else f"| Año | Tasa de positivos | {u.capitalize()}s con el corte aplicado |\n|---|---|---|"
    nota = ("En un día casi todas las colonias con robo tienen exactamente 1, así que el percentil 80 entre ellas es 1 y el 20 % no\n"
            "distingue a nadie: la etiqueta diaria es «tuvo al menos 1 robo».") if es_dia else (
        f"El corte «se aplica» cuando el percentil 80 de los conteos {DEL[granularidad]}, calculado solo entre las colonias con al\n"
        "menos 1 robo, es 2 o más: deja fuera a colonias que sí tuvieron robo. Si es 1, todas las colonias con robo son positivas.")
    return f"""## {TITULOS[granularidad]}

Panel: {d['filas']:,} filas = {d['colonias']} colonias x {d['periodos']} periodos. Corte de datos {corte_datos}; hash del dataset `{hash_dataset[:12]}`. Semilla {config.SEMILLA}.

| Medida | Valor |
|---|---|
| Robos por {u} en la ciudad, promedio (mediana) | {d['robos_promedio_ciudad']:.1f} ({d['robos_mediana_ciudad']:.0f}) |
| Colonias con al menos 1 robo en un{'a' if granularidad == 'semana' else ''} {u} típic{'a' if granularidad == 'semana' else 'o'}, promedio (mediana) | {d['colonias_con_robo_promedio']:.1f} ({d['colonias_con_robo_mediana']:.0f}) de {d['colonias']}, el {d['colonias_con_robo_promedio'] / d['colonias'] * 100:.1f} % |
| Filas del panel con conteo cero | {d['pct_filas_cero']:.2f} % |
| Positivos por {u} (promedio) | {d['positivos_promedio_por_periodo']:.1f} |
| Tasa de positivos con la regla ({regla}) | {d['tasa_positivos']:.2f} % |
{fila_corte}
| Corte más alto | {d['corte_maximo']} robo{"" if d['corte_maximo'] == 1 else "s"} |

Por año:

{encabezado_anio}
{por_anio}

{nota}
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--hasta", help="último día con datos (YYYY-MM-DD); por defecto, el corte automático")
    hasta = parser.parse_args().hasta
    secciones, hashes = [], {}
    with corridas.registrar("DIAGNOSTICO", parametros={"hasta": hasta}) as c:
        registros = leer_vista(crear_engine())
        for g in config.GRANULARIDADES:
            panel, reporte = construir_panel(registros, g, hasta)
            hashes[g] = hash_panel(panel)
            secciones.append(seccion(g, dispersion(panel, g), reporte["corte"], hashes[g]))
        c.update(hash_dataset=hashes["dia"], corte=reporte["corte"], resultado={"hash_dataset_por_granularidad": hashes})
    config.REPORTES.mkdir(parents=True, exist_ok=True)
    ruta = config.REPORTES / "diagnostico_dispersion.md"
    ruta.write_text("# Diagnóstico de dispersión\n\nGenerado con `python -m pipeline.diagnostico`. Un apartado por granularidad.\n\n"
                    + "\n".join(secciones), encoding="utf-8")
    print(f"escrito {ruta}")


if __name__ == "__main__":
    main()
