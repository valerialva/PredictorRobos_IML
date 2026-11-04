"""Catálogo cerrado de tipos de robo (solo lectura)."""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import get_db, usuario_actual
from ..docs_api import respuestas
from ..models import TipoRobo
from ..schemas import TipoRoboSalida

router = APIRouter(prefix="/tipos-robo", tags=["Catálogos"], dependencies=[Depends(usuario_actual)])


@router.get("", response_model=list[TipoRoboSalida], summary="Listar tipos de robo",
            description="Catálogo cerrado de los tipos de robo activos (7), ordenado por nombre. Solo lectura. Roles: MANDO, ANALISTA y ADMIN_DATOS.",
            responses=respuestas(401))
def listar(db: Annotated[Session, Depends(get_db)]) -> list[TipoRobo]:
    return list(db.scalars(select(TipoRobo).where(TipoRobo.activo).order_by(TipoRobo.nombre)))
