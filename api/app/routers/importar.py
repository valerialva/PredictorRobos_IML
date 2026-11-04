"""Importación de CSV con hash por archivo (SC-008 L1).

`POST /accidentes/importar-csv` recibe el archivo como cuerpo `text/csv` (sin multipart: no hay dependencia nueva). El hash SHA-256 del contenido va en
`lote_carga.hash_archivo` (único): el mismo archivo no se importa dos veces. Cada fila se valida; las inválidas se rechazan con su motivo y las válidas
entran en una sola transacción como origen CSV, con su lote, su fila de origen y su historial. Nunca se lee ni se guarda calle ni dato personal.
"""
import csv
import hashlib
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import insert, select, text
from sqlalchemy.orm import Session

from ..deps import ADMIN_DATOS, ANALISTA, ErrorNegocio, get_db, requerir
from ..docs_api import respuestas
from ..etl.cargar import _decodificar, construir_lookup, norm
from ..models import BitacoraAuditoria, HistorialRobo, LoteCarga, RoboReportado, TipoRobo, Usuario
from ..schemas import ImportacionSalida, LoteSalida, LotesSalida, RechazoCsv, hoy_mx
from .auth import _ip

router = APIRouter(tags=["Importación CSV"])
Sesion = Annotated[Session, Depends(get_db)]
MAX_BYTES = 1_000_000
REQUERIDAS = ("fecha_hecho", "tipo_robo", "colonia", "forma_accion")
MAX_RECHAZOS = 200
FORMAS = {"con violencia": "CON_VIOLENCIA", "sin violencia": "SIN_VIOLENCIA"}


def _filas(cuerpo: bytes) -> tuple[list[str], list[list[str]]]:
    """Encabezado normalizado y filas de datos (sin las vacías). Acepta BOM, CRLF y una línea en MacRoman (como el ETL)."""
    lineas = (_decodificar(l).replace("\xa0", " ") for l in cuerpo.removeprefix(b"\xef\xbb\xbf").splitlines())
    lector = csv.reader(lineas)
    try:
        encabezado = [norm(c) for c in next(lector)]
    except StopIteration:
        raise ErrorNegocio(422, "El archivo está vacío.")
    faltan = [c for c in REQUERIDAS if c not in encabezado]
    if faltan:
        raise ErrorNegocio(422, f"Faltan columnas: {', '.join(faltan)}. Se esperan {', '.join(REQUERIDAS)}.")
    filas = [f for f in lector if any(c.strip() for c in f)]
    if not filas:
        raise ErrorNegocio(422, "El archivo no tiene filas de datos.")
    return encabezado, filas


def _validar(encabezado: list[str], filas: list[list[str]], lookup: dict[str, int], tipos: dict[str, int], hoy: date) -> tuple[list[dict], list[RechazoCsv]]:
    """(filas válidas con `fila_origen`, rechazos con su motivo). Un solo motivo por fila: el primero que falla."""
    posicion = {c: encabezado.index(c) for c in REQUERIDAS}
    validas: list[dict] = []
    rechazos: list[RechazoCsv] = []
    for n, f in enumerate(filas, start=1):
        if len(f) < len(encabezado):
            rechazos.append(RechazoCsv(fila=n, motivo="fila incompleta (faltan columnas)"))
            continue
        crudo = {c: f[i].strip() for c, i in posicion.items()}
        try:
            fecha = date.fromisoformat(crudo["fecha_hecho"])
        except ValueError:
            rechazos.append(RechazoCsv(fila=n, motivo="fecha inválida (use AAAA-MM-DD)"))
            continue
        if fecha > hoy:
            rechazos.append(RechazoCsv(fila=n, motivo="fecha futura"))
        elif crudo["tipo_robo"].upper() not in tipos:
            rechazos.append(RechazoCsv(fila=n, motivo=f"tipo de robo desconocido: {crudo['tipo_robo'][:40]}"))
        elif norm(crudo["colonia"]) not in lookup:
            rechazos.append(RechazoCsv(fila=n, motivo=f"colonia no encontrada: {crudo['colonia'][:60]}"))
        elif norm(crudo["forma_accion"]).replace("_", " ") not in FORMAS:
            rechazos.append(RechazoCsv(fila=n, motivo=f"forma de acción inválida (CON_VIOLENCIA o SIN_VIOLENCIA): {crudo['forma_accion'][:30]}"))
        else:
            validas.append({"fila_origen": n, "fecha_hecho": fecha, "id_tipo_robo": tipos[crudo["tipo_robo"].upper()], "id_colonia": lookup[norm(crudo["colonia"])],
                            "forma_accion": FORMAS[norm(crudo["forma_accion"]).replace("_", " ")]})
    return validas, rechazos


@router.post("/accidentes/importar-csv", response_model=ImportacionSalida, status_code=status.HTTP_201_CREATED,
             summary="Importar accidentes desde un CSV",
             description=("El archivo va como cuerpo de la petición con `Content-Type: text/csv` (no multipart), hasta 1 MB. Columnas obligatorias: fecha_hecho, tipo_robo, colonia, forma_accion; "
                          "cualquier otra (p. ej. calle) se ignora y nunca se guarda. Cada fila se valida: las inválidas se rechazan con su motivo y las válidas entran en una sola transacción "
                          "con origen CSV, su lote e historial. El mismo archivo (hash SHA-256) no se importa dos veces. Solo ANALISTA y ADMIN_DATOS."),
             responses=respuestas(401, 403, 409, 413, 415, 422, r201="Importación hecha: filas leídas, insertadas y rechazadas.",
                                  r409="Ese archivo ya se importó.", r422="Archivo vacío, faltan columnas o ninguna fila es válida."))
async def importar_csv(request: Request, db: Sesion, usuario: Annotated[Usuario, Depends(requerir(ANALISTA, ADMIN_DATOS))],
                       nombre_archivo: Annotated[str, Query(min_length=1, max_length=255, description="Nombre del archivo, para el lote")] = "importacion.csv") -> ImportacionSalida:
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "text/csv":
        raise ErrorNegocio(415, "Envíe el archivo como cuerpo de la petición con Content-Type: text/csv.")
    declarado = request.headers.get("content-length", "")
    if declarado.isdigit() and int(declarado) > MAX_BYTES:
        raise ErrorNegocio(413, "El archivo pesa más de 1 MB; divídalo en archivos más chicos.")
    cuerpo = await request.body()
    if len(cuerpo) > MAX_BYTES:
        raise ErrorNegocio(413, "El archivo pesa más de 1 MB; divídalo en archivos más chicos.")
    # ponytail: el trabajo de base de datos corre en el hilo del evento; con 1 MB como máximo son unos 20 mil renglones y dura décimas de segundo.
    return _importar(db, usuario, request, cuerpo, Path(nombre_archivo).name or "importacion.csv")


def _importar(db: Session, usuario: Usuario, request: Request, cuerpo: bytes, nombre: str) -> ImportacionSalida:
    huella = hashlib.sha256(cuerpo).hexdigest()
    previo = db.scalar(select(LoteCarga).where(LoteCarga.hash_archivo == huella))
    if previo is not None:
        raise ErrorNegocio(409, f"Ese archivo ya se importó (lote {previo.id_lote}, el {previo.cargado_en:%Y-%m-%d %H:%M}); no se vuelve a cargar.")
    encabezado, filas = _filas(cuerpo)
    tipos = dict(db.execute(select(TipoRobo.clave, TipoRobo.id_tipo_robo).where(TipoRobo.activo)).all())
    validas, rechazos = _validar(encabezado, filas, construir_lookup(db), tipos, hoy_mx())
    if not validas:  # sin lote: el hash no se quema y el archivo corregido se puede enviar
        raise ErrorNegocio(422, f"Ninguna fila es válida; primer rechazo: fila {rechazos[0].fila}: {rechazos[0].motivo}.")
    lote = LoteCarga(id_usuario=usuario.id_usuario, tipo_carga="CSV", nombre_archivo=nombre, hash_archivo=huella, version_dataset=f"csv-{huella[:12]}",
                     fecha_corte=max(v["fecha_hecho"] for v in validas), registros_leidos=len(filas), registros_validos=len(validas),
                     registros_excluidos=len(rechazos), estado="PROCESADO")
    db.add(lote)
    db.flush()
    nuevas = db.execute(insert(RoboReportado).returning(RoboReportado.id_robo, RoboReportado.fila_origen),
                        [{**v, "id_lote": lote.id_lote, "origen": "CSV", "estado_colonia": "VALIDADA"} for v in validas]).all()
    por_fila = {v["fila_origen"]: v for v in validas}
    db.execute(insert(HistorialRobo), [
        {"id_robo": id_robo, "id_usuario": usuario.id_usuario, "accion": "CREAR", "valores_anteriores": None, "motivo": None,
         "valores_nuevos": {"fecha_hecho": por_fila[fila]["fecha_hecho"].isoformat(), "id_tipo_robo": por_fila[fila]["id_tipo_robo"],
                            "id_colonia": por_fila[fila]["id_colonia"], "forma_accion": por_fila[fila]["forma_accion"], "estado_colonia": "VALIDADA",
                            "eliminado": False, "requiere_verificacion": False}} for id_robo, fila in nuevas])
    db.add(BitacoraAuditoria(id_usuario=usuario.id_usuario, accion="IMPORTAR_CSV", endpoint="/v1/accidentes/importar-csv", metodo_http="POST",
                             codigo_respuesta=201, ip_origen=_ip(request)))
    db.commit()
    return ImportacionSalida(id_lote=lote.id_lote, nombre_archivo=nombre, leidas=len(filas), insertadas=len(validas), rechazadas=len(rechazos),
                             rechazos=rechazos[:MAX_RECHAZOS], rechazos_omitidos=max(len(rechazos) - MAX_RECHAZOS, 0),
                             columnas_ignoradas=[c for c in encabezado if c and c not in REQUERIDAS])


@router.get("/lotes", response_model=LotesSalida, summary="Lotes de carga",
             description="Últimos lotes de carga (FISCALIA y CSV) con conteos de filas leídas, válidas y excluidas, estado y quién los cargó; sin el hash del archivo. Solo ANALISTA y ADMIN_DATOS.",
             responses=respuestas(401, 403, 422))
def lotes(db: Sesion, _: Annotated[Usuario, Depends(requerir(ANALISTA, ADMIN_DATOS))], limite: Annotated[int, Query(ge=1, le=200)] = 50) -> LotesSalida:
    filas = db.execute(text("SELECT l.id_lote, l.tipo_carga, l.nombre_archivo, l.fecha_corte, l.registros_leidos, l.registros_validos, l.registros_excluidos, "
                            "l.estado, l.cargado_en, u.correo FROM lote_carga l JOIN usuario u ON u.id_usuario = l.id_usuario ORDER BY l.id_lote DESC LIMIT :n"),
                      {"n": limite}).mappings().all()
    return LotesSalida(lotes=[LoteSalida(**f) for f in filas])
