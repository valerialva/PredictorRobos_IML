"""Módulo CRUD de accidentes (robo_reportado). Borrado lógico (RN1); toda escritura deja
historial_robo en la misma transacción (RN2); solo los 5 campos de la encuesta son editables (RN3, SC-001); no se modifica un eliminado (SC-002) ni se restaura con colonia o tipo inactivos (RN4)."""
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import BigInteger, Boolean, Column, Date, DateTime, Integer, MetaData, String, Table, false, func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

from ..deps import ADMIN_DATOS, ANALISTA, ErrorNegocio, exigir_rol, get_db, requerir, usuario_actual
from ..models import Colonia, HistorialRobo, RoboReportado, TipoRobo, Usuario
from ..schemas import (
    AccidenteActualizar, AccidenteCrear, AccidenteSalida, EstadoColonia, HistorialSalida, Origen, Pagina,
)

router = APIRouter(prefix="/accidentes", tags=["Accidentes"])

# La vista vive en un MetaData aparte para que Alembic autogenerate no intente crearla como tabla.
_v = Table(
    "v_accidentes_activos", MetaData(),
    Column("id_robo", BigInteger), Column("fecha_hecho", Date), Column("id_tipo_robo", Integer),
    Column("tipo_robo", String), Column("id_colonia", Integer), Column("colonia", String),
    Column("forma_accion", String), Column("estado_colonia", String), Column("origen", String),
    Column("creado_en", DateTime(timezone=True)), Column("actualizado_en", DateTime(timezone=True)),
    Column("requiere_verificacion", Boolean),
)
_COLUMNAS = ("id_robo", "fecha_hecho", "id_tipo_robo", "tipo_robo", "id_colonia", "colonia",
             "forma_accion", "estado_colonia", "origen", "creado_en", "actualizado_en", "requiere_verificacion")


def _base(incluir_eliminados: bool) -> Select:
    """Lectura normal: v_accidentes_activos. Con eliminados no hay vista posible: tabla directa."""
    if not incluir_eliminados:
        return select(*(_v.c[c] for c in _COLUMNAS), false().label("eliminado"))
    r, t, c = RoboReportado, TipoRobo, Colonia
    return (
        select(r.id_robo, r.fecha_hecho, r.id_tipo_robo, t.nombre.label("tipo_robo"), r.id_colonia,
               c.nombre_oficial.label("colonia"), r.forma_accion, r.estado_colonia, r.origen,
               r.creado_en, r.actualizado_en, r.requiere_verificacion, r.eliminado)
        .join(t, t.id_tipo_robo == r.id_tipo_robo)
        .outerjoin(c, c.id_colonia == r.id_colonia)
    )


def _leer(db: Session, id_robo: int, incluir_eliminados: bool = False) -> dict[str, Any]:
    sq = _base(incluir_eliminados).subquery()
    fila = db.execute(select(sq).where(sq.c.id_robo == id_robo)).mappings().first()
    if fila is None:
        raise ErrorNegocio(404, f"No existe el accidente {id_robo}.")
    return dict(fila)


def _bloquear(db: Session, id_robo: int) -> RoboReportado:
    robo = db.scalar(select(RoboReportado).where(RoboReportado.id_robo == id_robo).with_for_update())
    if robo is None:
        raise ErrorNegocio(404, f"No existe el accidente {id_robo}.")
    return robo


def _exigir_catalogos(db: Session, id_tipo_robo: int | None = None, id_colonia: int | None = None) -> None:
    if id_tipo_robo is not None and not db.scalar(
        select(TipoRobo.id_tipo_robo).where(TipoRobo.id_tipo_robo == id_tipo_robo, TipoRobo.activo)
    ):
        raise ErrorNegocio(422, f"El tipo de robo {id_tipo_robo} no existe o está inactivo.")
    if id_colonia is not None and not db.scalar(
        select(Colonia.id_colonia).where(Colonia.id_colonia == id_colonia, Colonia.activa)
    ):
        raise ErrorNegocio(422, f"La colonia {id_colonia} no existe o está inactiva.")


def _valores(robo: RoboReportado) -> dict[str, Any]:
    return {
        "fecha_hecho": robo.fecha_hecho.isoformat(), "id_tipo_robo": robo.id_tipo_robo,
        "id_colonia": robo.id_colonia, "forma_accion": robo.forma_accion,
        "estado_colonia": robo.estado_colonia, "eliminado": bool(robo.eliminado),
        "requiere_verificacion": bool(robo.requiere_verificacion),
    }


def _historial(db: Session, robo: RoboReportado, usuario: Usuario, accion: str,
               antes: dict[str, Any] | None, despues: dict[str, Any], motivo: str | None = None) -> None:
    db.add(HistorialRobo(id_robo=robo.id_robo, id_usuario=usuario.id_usuario, accion=accion,
                         valores_anteriores=antes, valores_nuevos=despues, motivo=motivo))


@router.get("", response_model=Pagina[AccidenteSalida])
def listar(
    db: Annotated[Session, Depends(get_db)],
    usuario: Annotated[Usuario, Depends(usuario_actual)],
    desde: date | None = None,
    hasta: date | None = None,
    id_colonia: int | None = None,
    id_tipo_robo: int | None = None,
    origen: Origen | None = None,
    estado_colonia: EstadoColonia | None = None,
    requiere_verificacion: bool | None = None,  # SC-001
    incluir_eliminados: bool = False,  # solo ADMIN_DATOS
    solo_eliminados: bool = False,  # solo ADMIN_DATOS
    orden: Literal["desc", "asc"] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    if incluir_eliminados or solo_eliminados:
        exigir_rol(db, usuario, ADMIN_DATOS)
    if desde and hasta and desde > hasta:
        raise ErrorNegocio(422, "desde no puede ser posterior a hasta.")
    sq = _base(incluir_eliminados or solo_eliminados).subquery()
    consulta = select(sq)
    if solo_eliminados:
        consulta = consulta.where(sq.c.eliminado)
    for columna, valor in (("id_colonia", id_colonia), ("id_tipo_robo", id_tipo_robo),
                           ("origen", origen), ("estado_colonia", estado_colonia),
                           ("requiere_verificacion", requiere_verificacion)):
        if valor is not None:
            consulta = consulta.where(sq.c[columna] == valor)
    if desde:
        consulta = consulta.where(sq.c.fecha_hecho >= desde)
    if hasta:
        consulta = consulta.where(sq.c.fecha_hecho <= hasta)
    total = db.scalar(select(func.count()).select_from(consulta.subquery()))
    ordenar = (sq.c.fecha_hecho.asc(), sq.c.id_robo.asc()) if orden == "asc" else (sq.c.fecha_hecho.desc(), sq.c.id_robo.desc())
    filas = db.execute(consulta.order_by(*ordenar).limit(page_size).offset((page - 1) * page_size)).mappings().all()
    return {"items": [dict(f) for f in filas], "total": total, "page": page, "page_size": page_size}


@router.get("/{id_robo}", response_model=AccidenteSalida)
def detalle(
    id_robo: int,
    db: Annotated[Session, Depends(get_db)],
    usuario: Annotated[Usuario, Depends(usuario_actual)],
    incluir_eliminados: bool = False,  # solo ADMIN_DATOS
) -> dict[str, Any]:
    if incluir_eliminados:
        exigir_rol(db, usuario, ADMIN_DATOS)
    return _leer(db, id_robo, incluir_eliminados)


@router.post("", response_model=AccidenteSalida, status_code=status.HTTP_201_CREATED)
def crear(datos: AccidenteCrear, db: Annotated[Session, Depends(get_db)],
          usuario: Annotated[Usuario, Depends(requerir(ANALISTA, ADMIN_DATOS))]) -> dict[str, Any]:
    """Alta por encuesta: origen ENCUESTA, sin lote, colonia del catálogo (nace VALIDADA)."""
    _exigir_catalogos(db, datos.id_tipo_robo, datos.id_colonia)
    robo = RoboReportado(**datos.model_dump(), origen="ENCUESTA", estado_colonia="VALIDADA")
    db.add(robo)
    db.flush()
    _historial(db, robo, usuario, "CREAR", None, _valores(robo))
    db.commit()
    return _leer(db, robo.id_robo)


@router.patch("/{id_robo}", response_model=AccidenteSalida)
def modificar(id_robo: int, datos: AccidenteActualizar, db: Annotated[Session, Depends(get_db)],
              usuario: Annotated[Usuario, Depends(requerir(ANALISTA, ADMIN_DATOS))]) -> dict[str, Any]:
    robo = _bloquear(db, id_robo)
    if robo.eliminado:
        raise ErrorNegocio(409, f"El accidente {id_robo} está eliminado; restáurelo antes de modificarlo.")
    cambios = {k: v for k, v in datos.model_dump(exclude_unset=True).items() if getattr(robo, k) != v}
    if not cambios:  # nada cambió: no se ensucia el historial
        return _leer(db, id_robo)
    _exigir_catalogos(db, cambios.get("id_tipo_robo"), cambios.get("id_colonia"))
    antes = _valores(robo)
    for campo, valor in cambios.items():
        setattr(robo, campo, valor)
    if "id_colonia" in cambios:
        robo.estado_colonia = "VALIDADA"  # ck_robo_colonia_validada
    robo.actualizado_en = func.now()
    _historial(db, robo, usuario, "MODIFICAR", antes, _valores(robo))
    db.commit()
    return _leer(db, id_robo)


@router.delete("/{id_robo}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar(
    id_robo: int,
    motivo: Annotated[str, Query(min_length=5, max_length=200, description="Obligatorio (RN1)")],
    db: Annotated[Session, Depends(get_db)],
    usuario: Annotated[Usuario, Depends(requerir(ADMIN_DATOS))],
) -> None:
    robo = _bloquear(db, id_robo)
    if robo.eliminado:
        raise ErrorNegocio(409, f"El accidente {id_robo} ya está eliminado.")
    antes = _valores(robo)
    robo.eliminado = True
    robo.actualizado_en = func.now()
    _historial(db, robo, usuario, "ELIMINAR", antes, _valores(robo), motivo)
    db.commit()


@router.post("/{id_robo}/restaurar", response_model=AccidenteSalida)
def restaurar(id_robo: int, db: Annotated[Session, Depends(get_db)],
              usuario: Annotated[Usuario, Depends(requerir(ADMIN_DATOS))]) -> dict[str, Any]:
    robo = _bloquear(db, id_robo)
    if not robo.eliminado:
        raise ErrorNegocio(409, f"El accidente {id_robo} está vigente; no hay nada que restaurar.")
    # RN4: no se reintroduce un registro vigente que apunte a catálogos dados de baja
    if robo.id_colonia is not None and not db.scalar(
        select(Colonia.id_colonia).where(Colonia.id_colonia == robo.id_colonia, Colonia.activa)
    ):
        raise ErrorNegocio(409, f"No se puede restaurar el accidente {id_robo}: reactive la colonia {robo.id_colonia} primero.")
    if not db.scalar(select(TipoRobo.id_tipo_robo).where(TipoRobo.id_tipo_robo == robo.id_tipo_robo, TipoRobo.activo)):
        raise ErrorNegocio(409, f"No se puede restaurar el accidente {id_robo}: reactive el tipo de robo {robo.id_tipo_robo} primero.")
    antes = _valores(robo)
    robo.eliminado = False
    robo.actualizado_en = func.now()
    _historial(db, robo, usuario, "RESTAURAR", antes, _valores(robo))
    db.commit()
    return _leer(db, id_robo)


@router.get("/{id_robo}/historial", response_model=list[HistorialSalida],
            dependencies=[Depends(requerir(ANALISTA, ADMIN_DATOS))])
def historial(id_robo: int, db: Annotated[Session, Depends(get_db)]) -> list[HistorialRobo]:
    if not db.scalar(select(RoboReportado.id_robo).where(RoboReportado.id_robo == id_robo)):
        raise ErrorNegocio(404, f"No existe el accidente {id_robo}.")
    return list(db.scalars(
        select(HistorialRobo).where(HistorialRobo.id_robo == id_robo).order_by(HistorialRobo.id_historial.desc())
    ))
