"""Construye el panel colonia-periodo desde v_accidentes_activos (D2, D5, D8).

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES).
Uso: docker compose run --rm pipeline python -m pipeline.panel --granularidad dia
"""
import argparse
import hashlib
import json
import re
import unicodedata

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from .config import FRACCION_MES_MINIMO, GRANULARIDADES, validar_granularidad
from . import corridas
from .db import crear_engine

CONSULTA = """
    SELECT fecha_hecho, id_colonia, estado_colonia, id_tipo_robo, tipo_robo, forma_accion
    FROM v_accidentes_activos
"""
FORMAS = {"CON_VIOLENCIA": "robos_con_violencia", "SIN_VIOLENCIA": "robos_sin_violencia"}


def columna_de_tipo(nombre: str) -> str:
    """'ROBO A CASA HABITACIÓN' -> 'robos_tipo_casa_habitacion' (la vista no trae tipo_robo.clave)."""
    plano = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode().lower()
    return "robos_tipo_" + re.sub(r"\s+", "_", re.sub(r"^robos? (a |de )?", "", plano).strip())


def leer_vista(engine: Engine) -> pd.DataFrame:
    with engine.connect() as conexion:
        return pd.read_sql(text(CONSULTA), conexion, parse_dates=["fecha_hecho"])


def periodo_de(fechas: pd.Series, granularidad: str) -> pd.Series:
    """Inicio del periodo de cada fecha: el mismo día, o el lunes de su semana ISO."""
    dias = fechas.dt.normalize()
    if validar_granularidad(granularidad) == "dia":
        return dias
    return dias - pd.to_timedelta(dias.dt.weekday, unit="D")


def corte_automatico(fechas: pd.Series) -> pd.Timestamp:
    """Última fecha con datos reales: ignora los meses con menos de FRACCION_MES_MINIMO de la mediana mensual.

    Sin esto, una carga que termina antes (o unos registros sueltos después) dejaría meses de ceros falsos.
    """
    mes = fechas.dt.to_period("M")
    por_mes = mes.value_counts()
    suficientes = por_mes[por_mes >= FRACCION_MES_MINIMO * por_mes.median()].index
    return fechas[mes.isin(suficientes)].max().normalize()


def construir_panel(registros: pd.DataFrame, granularidad: str, hasta: str | None = None) -> tuple[pd.DataFrame, dict]:
    """Panel completo colonia x periodo (con ceros) y reporte de lo que quedó fuera.

    Columnas: id_colonia, periodo, robos (total), un conteo por cada tipo de robo presente (en orden de
    id_tipo_robo) y robos_con_violencia / robos_sin_violencia. Un registro sin forma_accion cuenta en el
    total y en su tipo, pero en ninguna de las dos formas; el reporte dice cuántos son.
    Solo entran registros VALIDADA (D5). El universo son las colonias con al menos un registro (D8).
    `hasta` (YYYY-MM-DD) fija el último día con datos; sin él se usa `corte_automatico`. Los registros
    posteriores quedan fuera. La granularidad `semana` suma este mismo panel diario (ver `_a_semanas`).
    """
    g = validar_granularidad(granularidad)
    if g == "semana":
        return _a_semanas(*construir_panel(registros, "dia", hasta))
    es_valido = registros["estado_colonia"] == "VALIDADA"
    validos = registros[es_valido].copy()
    if validos.empty:
        raise ValueError("no hay registros VALIDADA para construir el panel")
    validos["id_colonia"] = validos["id_colonia"].astype("int64")
    corte = pd.Timestamp(hasta) if hasta else corte_automatico(validos["fecha_hecho"])
    despues_del_corte = int((validos["fecha_hecho"].dt.normalize() > corte).sum())
    validos = validos[validos["fecha_hecho"].dt.normalize() <= corte].copy()
    if validos.empty:
        raise ValueError(f"no hay registros VALIDADA hasta {corte.date()}")
    validos["periodo"] = periodo_de(validos["fecha_hecho"], g)
    periodos = pd.date_range(validos["periodo"].min(), corte, freq="D")
    colonias = sorted(validos["id_colonia"].unique())
    malla = pd.MultiIndex.from_product([colonias, periodos], names=["id_colonia", "periodo"])

    indicadores = pd.DataFrame({"robos": 1}, index=validos.index)
    tipos = validos[["id_tipo_robo", "tipo_robo"]].drop_duplicates().sort_values("id_tipo_robo")
    for id_tipo, nombre in tipos.itertuples(index=False):
        indicadores[columna_de_tipo(nombre)] = validos["id_tipo_robo"] == id_tipo
    for forma, columna in FORMAS.items():
        indicadores[columna] = validos["forma_accion"] == forma
    conteos = indicadores.astype("int32").groupby([validos["id_colonia"], validos["periodo"]]).sum()
    panel = conteos.reindex(malla, fill_value=0).reset_index()

    reporte = {
        "granularidad": g,
        "registros_leidos": len(registros),
        "excluidos_sin_colonia": int((~es_valido).sum()),
        "excluidos_por_estado": registros.loc[~es_valido, "estado_colonia"].value_counts().to_dict(),
        "registros_despues_del_corte": despues_del_corte,
        "registros_en_periodo_incompleto": 0,  # solo la semana descarta periodos (ver _a_semanas)
        "registros_sin_forma_accion": int((~validos["forma_accion"].isin(list(FORMAS))).sum()),  # en el total, no en con/sin
        "registros_en_panel": int(panel["robos"].sum()),
        "colonias": len(colonias),
        "periodos": len(periodos),
        "corte": str(corte.date()),
        "corte_automatico": hasta is None,
    }
    return panel, reporte


def _a_semanas(diario: pd.DataFrame, reporte: dict) -> tuple[pd.DataFrame, dict]:
    """Panel semanal: suma del panel diario por semana ISO (el periodo es el lunes).

    Solo quedan las semanas completas dentro del rango de los datos; las incompletas del inicio y del
    final se descartan y el reporte dice cuántas son, qué fechas cubren y cuántos registros tenían.
    """
    primero, ultimo = diario["periodo"].min(), diario["periodo"].max()
    semana = periodo_de(diario["periodo"], "semana")
    seis_dias = pd.to_timedelta(6, unit="D")
    al_inicio = semana < primero
    al_final = ~al_inicio & (semana + seis_dias > ultimo)
    completa = ~al_inicio & ~al_final
    if not completa.any():
        raise ValueError(f"no hay ninguna semana completa entre {primero.date()} y {ultimo.date()}")

    def descartadas(mascara: pd.Series) -> dict:
        if not mascara.any():
            return {"semanas": 0}
        inicios = semana[mascara].drop_duplicates()
        return {"semanas": len(inicios), "desde": str(inicios.min().date()),
                "hasta": str((inicios.max() + seis_dias).date()), "registros": int(diario.loc[mascara, "robos"].sum())}

    descarte = {"inicio": descartadas(al_inicio), "final": descartadas(al_final)}
    panel = diario[completa].assign(periodo=semana[completa]).groupby(["id_colonia", "periodo"], as_index=False).sum()
    reporte = {**reporte, "granularidad": "semana", "semanas_descartadas": descarte,
               "registros_en_periodo_incompleto": int(diario.loc[~completa, "robos"].sum()),
               "registros_en_panel": int(panel["robos"].sum()), "periodos": int(panel["periodo"].nunique())}
    return panel, reporte


HASH_ALGORITMO = 2  # se guarda en version_modelo.hiperparametros: 1 = hash_panel_v1 (con etiqueta, sin nombres de columna)


def hash_panel(panel: pd.DataFrame) -> str:
    """SHA-256 del contenido del panel sin la columna `etiqueta` (se deriva de `robos`) y con los nombres de columna:
    el mismo dataset da el mismo hash en todos los módulos, etiquetado o no (R16)."""
    datos = panel.drop(columns="etiqueta", errors="ignore")
    resumen = hashlib.sha256(",".join(map(str, datos.columns)).encode())
    resumen.update(pd.util.hash_pandas_object(datos, index=False).to_numpy().tobytes())
    return resumen.hexdigest()


def hash_panel_v1(panel: pd.DataFrame) -> str:
    """Hash anterior (algoritmo 1): solo para reconocer las versiones registradas antes de R16, que `predecir` calculó sobre el panel etiquetado."""
    return hashlib.sha256(pd.util.hash_pandas_object(panel, index=False).to_numpy().tobytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--granularidad", choices=GRANULARIDADES, required=True)
    parser.add_argument("--hasta", help="último día con datos (YYYY-MM-DD); por defecto, el corte automático")
    args = parser.parse_args()
    with corridas.registrar("PANEL", args.granularidad, parametros={"hasta": args.hasta}) as c:
        panel, reporte = construir_panel(leer_vista(crear_engine()), args.granularidad, args.hasta)
        reporte["hash_dataset"] = hash_panel(panel)
        c.update(hash_dataset=reporte["hash_dataset"], hash_algoritmo=HASH_ALGORITMO, corte=reporte["corte"], resultado=reporte)
    print(json.dumps(reporte, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
