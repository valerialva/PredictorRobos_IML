"""CRUD de colonias. La baja es lógica (activa=false): hay FKs desde robos, predicciones y alias."""
import unicodedata
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..deps import ADMIN_DATOS, ErrorNegocio, get_db, requerir, usuario_actual
from ..models import Colonia
from ..schemas import ColoniaActualizar, ColoniaCrear, ColoniaSalida, Pagina

router = APIRouter(prefix="/colonias", tags=["Colonias"])


def normalizar(nombre: str) -> str:
    """'Valle de Señora' -> 'valle de senora' (misma regla que nombre_normalizado del seed)."""
    sin_acentos = "".join(c for c in unicodedata.normalize("NFKD", nombre) if not unicodedata.combining(c))
    return " ".join(sin_acentos.lower().split())


def _obtener(db: Session, id_colonia: int) -> Colonia:
    colonia = db.get(Colonia, id_colonia)
    if colonia is None:
        raise ErrorNegocio(404, f"No existe la colonia {id_colonia}.")
    return colonia


def _sin_duplicado(db: Session, colonia: Colonia) -> None:
    # en alta id_colonia es None y `!= None` compila a IS NOT NULL (todas las demás)
    otra = select(Colonia.id_colonia).where(Colonia.id_colonia != colonia.id_colonia)
    if db.scalar(otra.where(Colonia.nombre_normalizado == colonia.nombre_normalizado)):
        raise ErrorNegocio(409, f"Ya existe una colonia llamada «{colonia.nombre_oficial}».")
    if colonia.clave_cartografica and db.scalar(otra.where(Colonia.clave_cartografica == colonia.clave_cartografica)):
        raise ErrorNegocio(409, f"Ya existe una colonia con la clave cartográfica {colonia.clave_cartografica}.")


@router.get("", response_model=Pagina[ColoniaSalida], dependencies=[Depends(usuario_actual)])
def listar(
    db: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query(description="Texto contenido en el nombre (sin acentos ni mayúsculas)")] = None,
    cartografia_validada: bool | None = None,
    activa: bool | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    consulta = select(Colonia)
    if q:
        consulta = consulta.where(Colonia.nombre_normalizado.contains(normalizar(q), autoescape=True))
    if cartografia_validada is not None:
        consulta = consulta.where(Colonia.cartografia_validada == cartografia_validada)
    if activa is not None:
        consulta = consulta.where(Colonia.activa == activa)
    total = db.scalar(select(func.count()).select_from(consulta.subquery()))
    filas = db.scalars(
        consulta.order_by(Colonia.nombre_normalizado).limit(page_size).offset((page - 1) * page_size)
    ).all()
    return {"items": filas, "total": total, "page": page, "page_size": page_size}


@router.get("/{id_colonia}", response_model=ColoniaSalida, dependencies=[Depends(usuario_actual)])
def detalle(id_colonia: int, db: Annotated[Session, Depends(get_db)]) -> Colonia:
    return _obtener(db, id_colonia)


@router.post("", response_model=ColoniaSalida, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(requerir(ADMIN_DATOS))])
def crear(datos: ColoniaCrear, db: Annotated[Session, Depends(get_db)]) -> Colonia:
    colonia = Colonia(**datos.model_dump(), nombre_normalizado=normalizar(datos.nombre_oficial))
    _sin_duplicado(db, colonia)
    db.add(colonia)
    db.commit()
    return colonia


@router.patch("/{id_colonia}", response_model=ColoniaSalida, dependencies=[Depends(requerir(ADMIN_DATOS))])
def modificar(id_colonia: int, datos: ColoniaActualizar, db: Annotated[Session, Depends(get_db)]) -> Colonia:
    colonia = _obtener(db, id_colonia)
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(colonia, campo, valor)
    if "nombre_oficial" in datos.model_fields_set:
        colonia.nombre_normalizado = normalizar(colonia.nombre_oficial)
    if (colonia.latitud is None) != (colonia.longitud is None):
        raise ErrorNegocio(422, "latitud y longitud deben venir juntas o ninguna.")
    _sin_duplicado(db, colonia)
    db.commit()
    return colonia


@router.delete("/{id_colonia}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(requerir(ADMIN_DATOS))])
def dar_de_baja(id_colonia: int, db: Annotated[Session, Depends(get_db)]) -> None:
    colonia = _obtener(db, id_colonia)
    if not colonia.activa:
        raise ErrorNegocio(409, f"La colonia {id_colonia} ya está dada de baja.")
    colonia.activa = False
    db.commit()
