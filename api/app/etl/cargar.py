"""ETL de la Fiscalía: `docker compose exec api python -m app.etl.cargar`. Se puede repetir.

Lee de DATOS_DIR (por defecto /app/datos, montado desde ./datos):
  colonias.csv      nombre, municipio, lat, lon  -> catálogo `colonia` (solo municipio «León»)
  alias.csv         alias, colonia (opcional)    -> equivalencias manuales de nombre de colonia
  20XX.csv          delito, municipio, anio, mes_nombre, dia, colonia, calle, forma_accion

- Un `lote_carga` por archivo (hash SHA-256: el mismo archivo no se carga dos veces). `calle` no se lee.
- Colonia: nombre normalizado, luego sin el sufijo «León de los Aldama Guanajuato», luego alias. Lo que no
  resuelve entra como SIN_COLONIA y se corrige con alias.csv o desde el listado; al repetir el ETL, esos
  robos se reasignan solos (la fila del CSV es `fila_origen`). Todo en una sola transacción.
- Delitos fuera de los 7 del catálogo y fechas inválidas se excluyen y se reportan.
- Antes de la primera carga real se retiran (borrado lógico con motivo) los datos de ejemplo y de prueba.
- Escribe datos/reporte_sin_match.csv con los nombres que no resolvieron.
"""
import csv
import hashlib
import os
import re
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

from sqlalchemy import bindparam, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..db import engine
from ..models import Colonia, ColoniaAlias, LoteCarga, RoboReportado, TipoRobo, Usuario
from ..routers.accidentes import _historial, _valores

DATOS = Path(os.environ.get("DATOS_DIR", "/app/datos"))
LOTE_EJEMPLO = "muestra_fiscalia_ejemplo.csv"  # lote ficticio de app.seed
MOTIVO_RETIRO = "Dato de ejemplo o de prueba retirado antes de la carga real de la Fiscalía"
CAJA = (20.80, 21.40, -102.00, -101.35)  # mismos límites que ck_colonia_latitud/longitud
SUFIJO = re.compile(r"\s+(leon de los aldama guanajuato|leon guanajuato|leon de los aldama|guanajuato|leon)$")
MESES = {m: i for i, m in enumerate(
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(), start=1)}
DELITOS = {  # nombre normalizado de la Fiscalía -> tipo_robo.clave
    "robo a casa habitacion": "CASA_HABITACION", "robo a motocicleta": "MOTOCICLETA", "robo a negocio": "NEGOCIO",
    "robo a transeunte": "TRANSEUNTE", "robo de autopartes": "AUTOPARTES", "robo de vehiculo": "VEHICULO",
    "robos diversos": "DIVERSOS",
}
FORMAS = {"sin violencia": "SIN_VIOLENCIA", "con violencia": "CON_VIOLENCIA"}
CHUNK = 2000


def norm(texto: str) -> str:
    sin_acentos = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return " ".join(sin_acentos.lower().split())


def _decodificar(linea: bytes) -> str:
    try:
        return linea.decode("utf-8")
    except UnicodeDecodeError:
        return linea.decode("mac_roman")  # filas agregadas desde Excel en Mac (ó = 0x97, espacio duro = 0xCA)


def leer_csv(ruta: Path) -> list[dict[str, str]]:
    """Lee el CSV línea por línea: un archivo puede mezclar UTF-8 y MacRoman si se editó en Excel."""
    lineas = (_decodificar(l).replace("\xa0", " ") for l in ruta.read_bytes().removeprefix(b"\xef\xbb\xbf").splitlines())
    return list(csv.DictReader(lineas))


# ---------- Colonias y alias ----------
def cargar_colonias(s: Session) -> dict[str, int]:
    stats = Counter()
    existentes = {c.nombre_normalizado: c for c in s.scalars(select(Colonia))}
    for f in leer_csv(DATOS / "colonias.csv"):
        if f["municipio"].strip() != "León":
            stats["fuera de León (omitidas)"] += 1
            continue
        lat, lon = float(f["lat"]), float(f["lon"])
        if not (CAJA[0] <= lat <= CAJA[1] and CAJA[2] <= lon <= CAJA[3]):
            stats["coordenadas fuera de la caja de León (omitidas)"] += 1
            continue
        clave = norm(f["nombre"])
        c = existentes.get(clave)
        if c is None:
            existentes[clave] = c = Colonia(nombre_oficial=f["nombre"].strip(), nombre_normalizado=clave, latitud=lat, longitud=lon)
            s.add(c)
            stats["nuevas"] += 1
        elif (c.latitud, c.longitud) != (lat, lon):
            c.latitud, c.longitud = lat, lon
            stats["coordenadas actualizadas"] += 1
    s.flush()
    return stats


def cargar_alias_manuales(s: Session) -> Counter:
    stats = Counter()
    ruta = DATOS / "alias.csv"
    if not ruta.exists():
        return stats
    todas = {c.nombre_normalizado: c for c in s.scalars(select(Colonia))}
    for f in leer_csv(ruta):
        alias, colonia = norm(f.get("alias", "")), norm(f.get("colonia", ""))
        if not alias or not colonia:
            continue  # fila sin llenar (p. ej. copiada de reporte_sin_match.csv)
        destino = todas.get(colonia)
        if destino is None or not destino.activa:
            stats["alias con colonia inexistente o inactiva (ignorados)"] += 1
            print(f"  alias.csv: no existe (o está inactiva) la colonia «{f['colonia']}» (alias «{f['alias']}»)")
            continue
        repetida = todas.get(alias)  # el alias es el nombre de otra colonia activa
        if repetida is not None and repetida.activa and repetida.id_colonia != destino.id_colonia:
            if norm(f.get("fusionar", "")) not in ("si", "1", "x", "true"):
                stats["alias omitidos: coincide con una colonia activa (use fusionar=si)"] += 1
                print(f"  alias.csv: «{f['alias']}» ya es una colonia activa; ponga fusionar=si para fusionarla en «{f['colonia']}»")
                continue
            # fusión: los robos y alias de la repetida pasan al destino y la repetida se desactiva
            movidos = s.execute(update(RoboReportado).where(RoboReportado.id_colonia == repetida.id_colonia)
                                .values(id_colonia=destino.id_colonia, actualizado_en=func.now())
                                .execution_options(synchronize_session=False)).rowcount
            s.execute(update(ColoniaAlias).where(ColoniaAlias.id_colonia == repetida.id_colonia)
                      .values(id_colonia=destino.id_colonia).execution_options(synchronize_session=False))
            repetida.activa = False
            s.flush()
            stats["colonias fusionadas"] += 1
            stats["robos movidos por fusión"] += movidos
        s.execute(insert(ColoniaAlias).values(id_colonia=destino.id_colonia, alias_normalizado=alias, origen="MANUAL")
                  .on_conflict_do_update(index_elements=["alias_normalizado"], set_={"id_colonia": destino.id_colonia, "origen": "MANUAL"}))
        stats["alias manuales"] += 1
    s.flush()
    return stats


def construir_lookup(s: Session) -> dict[str, int]:
    colonias = {c.nombre_normalizado: c.id_colonia for c in s.scalars(select(Colonia).where(Colonia.activa))}
    alias = dict(s.execute(select(ColoniaAlias.alias_normalizado, ColoniaAlias.id_colonia)
                           .join(Colonia).where(Colonia.activa)).all())
    return {**alias, **colonias}  # el nombre oficial gana sobre un alias


# ---------- Lectura de un archivo anual ----------
def interpretar(ruta: Path, lookup: dict[str, int], tipos: dict[str, int], nuevos_alias: dict[str, int]) -> dict:
    """Valida el archivo completo en memoria. `fila_origen` es el número de fila de datos (1 = primera)."""
    validas: list[dict] = []
    excluidos: Counter = Counter()
    sin_match: Counter = Counter()
    sin_catalogar = 0
    hoy = date.today()
    resueltos: dict[str, int | None] = {}
    filas = leer_csv(ruta)
    for n, f in enumerate(filas, start=1):
        clave_tipo = DELITOS.get(norm(f["delito"]))
        if clave_tipo is None:
            excluidos[f"delito fuera del catálogo: {f['delito']}"] += 1
            continue
        if norm(f["municipio"]) != "leon":
            excluidos["municipio distinto de León"] += 1
            continue
        try:
            fecha = date(int(f["anio"]), MESES[norm(f["mes_nombre"])], int(f["dia"]))
        except (KeyError, ValueError):
            excluidos["fecha inválida"] += 1
            continue
        if fecha > hoy or fecha < date(2020, 1, 1):
            excluidos["fecha fuera de rango (futura o anterior a 2020)"] += 1
            continue
        crudo = norm(f["colonia"])
        if crudo not in resueltos:
            resueltos[crudo] = _resolver(crudo, lookup, nuevos_alias)
        id_colonia = resueltos[crudo]
        if id_colonia is None:
            if "no catalogado" in crudo or not crudo:
                sin_catalogar += 1
            else:
                sin_match[SUFIJO.sub("", crudo)] += 1  # se agrupa por nombre sin el sufijo de ciudad
        validas.append({
            "fila_origen": n, "id_tipo_robo": tipos[clave_tipo], "id_colonia": id_colonia, "fecha_hecho": fecha,
            "forma_accion": FORMAS.get(norm(f["forma_accion"])),
            "estado_colonia": "VALIDADA" if id_colonia else "SIN_COLONIA", "origen": "FISCALIA",
        })
    return {"leidas": len(filas), "validas": validas, "excluidos": excluidos, "sin_match": sin_match, "sin_catalogar": sin_catalogar}


def _resolver(crudo: str, lookup: dict[str, int], nuevos_alias: dict[str, int]) -> int | None:
    if not crudo or "no catalogado" in crudo:
        return None
    if crudo in lookup:
        return lookup[crudo]
    base = SUFIJO.sub("", crudo)
    if base != crudo and base in lookup:
        nuevos_alias[crudo] = lookup[base]  # variante con sufijo de ciudad: queda como alias FISCALIA
        return lookup[base]
    return None


# ---------- Carga ----------
def retirar_ejemplos(s: Session, admin: Usuario) -> int:
    if s.scalar(select(func.count()).select_from(LoteCarga).where(LoteCarga.nombre_archivo != LOTE_EJEMPLO)):
        return 0  # ya hubo una carga real: no se tocan los registros de encuesta posteriores
    lote = s.scalar(select(LoteCarga.id_lote).where(LoteCarga.nombre_archivo == LOTE_EJEMPLO))
    condicion = (RoboReportado.origen == "ENCUESTA") | (RoboReportado.id_lote == lote if lote else False)
    robos = s.scalars(select(RoboReportado).where(~RoboReportado.eliminado, condicion).with_for_update()).all()
    for r in robos:
        antes = _valores(r)
        r.eliminado = True
        r.actualizado_en = func.now()
        _historial(s, r, admin, "ELIMINAR", antes, _valores(r), MOTIVO_RETIRO)
    return len(robos)


def procesar_archivo(s: Session, ruta: Path, admin: Usuario, lookup: dict[str, int], tipos: dict[str, int],
                     nuevos_alias: dict[str, int], sin_match_total: Counter) -> None:
    digest = hashlib.sha256(ruta.read_bytes()).hexdigest()
    lote = s.scalar(select(LoteCarga).where(LoteCarga.hash_archivo == digest))
    otro = s.scalar(select(LoteCarga.id_lote).where(LoteCarga.nombre_archivo == ruta.name, LoteCarga.hash_archivo != digest))
    if lote is None and otro is not None:
        print(f"{ruta.name}: OMITIDO. Ya hay un lote con ese nombre y contenido distinto; cárguelo con otro nombre para no duplicar.")
        return
    datos = interpretar(ruta, lookup, tipos, nuevos_alias)
    sin_match_total.update(datos["sin_match"])
    validas = datos["validas"]
    con_colonia = sum(1 for v in validas if v["id_colonia"])
    excluidos = sum(datos["excluidos"].values())
    if lote is None:
        lote = LoteCarga(
            id_usuario=admin.id_usuario, tipo_carga="FISCALIA", nombre_archivo=ruta.name, hash_archivo=digest,
            version_dataset=f"fiscalia-{ruta.stem}", fecha_corte=max((v["fecha_hecho"] for v in validas), default=None),
            registros_leidos=datos["leidas"], registros_validos=len(validas), registros_excluidos=excluidos, estado="PROCESADO",
        )
        s.add(lote)
        s.flush()
        tabla = RoboReportado.__table__
        for i in range(0, len(validas), CHUNK):
            s.connection().execute(insert(tabla), [{**v, "id_lote": lote.id_lote} for v in validas[i:i + CHUNK]])
        accion, reasignadas = "cargado", 0
    else:  # ya cargado: solo se reasignan los SIN_COLONIA que ahora resuelven
        pendientes = dict((fila, id_robo) for id_robo, fila in s.execute(
            select(RoboReportado.id_robo, RoboReportado.fila_origen).where(
                RoboReportado.id_lote == lote.id_lote, RoboReportado.estado_colonia == "SIN_COLONIA", ~RoboReportado.eliminado)))
        cambios = [{"b_id": pendientes[v["fila_origen"]], "b_col": v["id_colonia"]}
                   for v in validas if v["id_colonia"] and v["fila_origen"] in pendientes]
        if cambios:
            tabla = RoboReportado.__table__
            s.connection().execute(
                update(tabla).where(tabla.c.id_robo == bindparam("b_id"))
                .values(id_colonia=bindparam("b_col"), estado_colonia="VALIDADA", actualizado_en=func.now()), cambios)
        accion, reasignadas = "ya cargado", len(cambios)
    print(f"{ruta.name}: {accion} · leídas {datos['leidas']} · válidas {len(validas)} · excluidas {excluidos} · "
          f"con colonia {con_colonia} · sin catalogar {datos['sin_catalogar']} · sin coincidencia {sum(datos['sin_match'].values())}"
          + (f" · reasignadas {reasignadas}" if accion == "ya cargado" else ""))
    for motivo, n in datos["excluidos"].items():
        print(f"    excluidas: {n} × {motivo}")


def main() -> None:
    archivos = sorted(p for p in DATOS.glob("*.csv") if re.fullmatch(r"20\d\d\.csv", p.name))
    if not archivos or not (DATOS / "colonias.csv").exists():
        raise SystemExit(f"Faltan archivos en {DATOS}: se esperan colonias.csv y los 20XX.csv de la Fiscalía.")
    sin_match_total: Counter = Counter()
    with Session(engine) as s, s.begin():
        admin = s.scalar(select(Usuario).where(Usuario.correo == "admin@ejemplo.mx"))
        tipos = dict(s.execute(select(TipoRobo.clave, TipoRobo.id_tipo_robo)).all())
        if admin is None or not tipos:
            raise SystemExit("Falta el seed (usuario admin y tipos de robo): corre `python -m app.seed` primero.")
        print("Colonias:", dict(cargar_colonias(s)) or "sin cambios")
        manuales = cargar_alias_manuales(s)
        if manuales:
            print("Alias:", dict(manuales))
        retiradas = retirar_ejemplos(s, admin)
        if retiradas:
            print(f"Retirados {retiradas} registros de ejemplo o de prueba (borrado lógico).")
        lookup = construir_lookup(s)
        nuevos_alias: dict[str, int] = {}
        for ruta in archivos:
            procesar_archivo(s, ruta, admin, lookup, tipos, nuevos_alias, sin_match_total)
        if nuevos_alias:
            s.execute(insert(ColoniaAlias).on_conflict_do_nothing(index_elements=["alias_normalizado"]),
                      [{"id_colonia": c, "alias_normalizado": a, "origen": "FISCALIA"} for a, c in nuevos_alias.items()])
            print(f"Alias de la Fiscalía nuevos o ya existentes: {len(nuevos_alias)}")
    ruta_reporte = DATOS / "reporte_sin_match.csv"
    with ruta_reporte.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["alias", "filas", "colonia"])  # llena «colonia» y pasa la fila a alias.csv
        w.writerows((a, n, "") for a, n in sin_match_total.most_common())
    print(f"Sin coincidencia: {len(sin_match_total)} nombres distintos ({sum(sin_match_total.values())} filas) -> {ruta_reporte.name}")


if __name__ == "__main__":
    main()
