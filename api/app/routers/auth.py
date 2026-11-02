"""Inicio de sesión: JWT de 30 min con `sub` y `rol` (A5). Mensaje único ante credenciales malas."""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import ErrorNegocio, get_db, rol_de, usuario_actual
from ..models import Usuario
from ..schemas import LoginEntrada, TokenSalida, UsuarioSalida
from ..seguridad import HASH_FALSO, MINUTOS_SESION, crear_token, verificar_password

router = APIRouter(prefix="/auth", tags=["Autenticación"])


def _salida(db: Session, usuario: Usuario) -> UsuarioSalida:
    return UsuarioSalida(id_usuario=usuario.id_usuario, correo=usuario.correo,
                         nombre_completo=usuario.nombre_completo, rol=rol_de(db, usuario))


@router.post("/login", response_model=TokenSalida)
def login(datos: LoginEntrada, db: Annotated[Session, Depends(get_db)]) -> TokenSalida:
    usuario = db.scalar(select(Usuario).where(Usuario.correo == datos.correo.strip().lower()))
    # siempre se verifica un hash, exista o no el correo, para no revelar qué usuarios existen
    correcta = verificar_password(datos.password, usuario.hash_password if usuario else HASH_FALSO)
    if usuario is None or not usuario.activo or not correcta:
        raise ErrorNegocio(401, "Correo o contraseña incorrectos.")
    salida = _salida(db, usuario)
    return TokenSalida(access_token=crear_token(usuario.id_usuario, salida.rol),
                       expires_in=MINUTOS_SESION * 60, usuario=salida)


@router.get("/me", response_model=UsuarioSalida)
def yo(usuario: Annotated[Usuario, Depends(usuario_actual)], db: Annotated[Session, Depends(get_db)]) -> UsuarioSalida:
    return _salida(db, usuario)
