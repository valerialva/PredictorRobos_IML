"""Sesión: JWT de 30 min con `sub` y `rol` (A5). Mensaje único ante credenciales malas.

Cada evento queda en `bitacora_auditoria`. R12: 5 fallos por minuto por IP o por usuario dan 429.
R14: LOGOUT y CAMBIO_PASSWORD invalidan los tokens emitidos antes (ver deps.usuario_actual).
"""
import ipaddress
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import cast, func, or_, select
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Session

from ..deps import ErrorNegocio, get_db, rol_de, usuario_actual
from ..docs_api import respuestas
from ..models import BitacoraAuditoria, Usuario
from ..schemas import CambiarPasswordEntrada, LoginEntrada, TokenSalida, UsuarioSalida
from ..seguridad import HASH_FALSO, MINUTOS_SESION, crear_token, hash_password, verificar_password

router = APIRouter(prefix="/auth", tags=["Autenticación"])

MAX_FALLOS = 5  # A5: 5 intentos por minuto
VENTANA = timedelta(seconds=60)
FALLOS = ("LOGIN_FALLIDO", "CAMBIO_PASSWORD_FALLIDO")
DEMASIADOS = "Demasiados intentos; espere un minuto e intente de nuevo."


def _salida(db: Session, usuario: Usuario) -> UsuarioSalida:
    return UsuarioSalida(id_usuario=usuario.id_usuario, correo=usuario.correo,
                         nombre_completo=usuario.nombre_completo, rol=rol_de(db, usuario))


def _ip(request: Request) -> str | None:
    # nginx fija X-Real-IP. ponytail: con la API publicada en :8000 un cliente directo puede falsearla;
    # el límite por usuario sigue valiendo. En producción no se publica el puerto de la API.
    crudo = request.headers.get("x-real-ip") or (request.client.host if request.client else "")
    try:
        return str(ipaddress.ip_address(crudo.strip()))
    except ValueError:
        return None


def _registrar(db: Session, accion: str, endpoint: str, codigo: int, ip: str | None, id_usuario: int | None) -> None:
    db.add(BitacoraAuditoria(id_usuario=id_usuario, accion=accion, endpoint=endpoint, metodo_http="POST",
                             codigo_respuesta=codigo, ip_origen=ip))
    db.commit()


def _exigir_cupo(db: Session, ip: str | None, id_usuario: int | None) -> None:
    """429 si hay MAX_FALLOS fallos en el último minuto desde esa IP o contra ese usuario. Los 429 no se registran: no alargan el bloqueo."""
    quien = [BitacoraAuditoria.ip_origen == cast(ip, INET)] if ip else []
    if id_usuario is not None:
        quien.append(BitacoraAuditoria.id_usuario == id_usuario)
    if not quien:
        return
    desde = datetime.now(timezone.utc) - VENTANA
    n = db.scalar(select(func.count()).select_from(BitacoraAuditoria).where(
        BitacoraAuditoria.accion.in_(FALLOS), BitacoraAuditoria.ocurrido_en > desde, or_(*quien)))
    if n >= MAX_FALLOS:
        raise ErrorNegocio(429, DEMASIADOS)


@router.post("/login", response_model=TokenSalida, summary="Iniciar sesión",
             description=("Entrega un token JWT (HS256, 30 minutos) a cambio de correo y contraseña. Es público: no exige token. "
                          "Úselo en el botón **Authorize** de Swagger con `Bearer <access_token>`. Ante credenciales malas el mensaje es único "
                          "(no revela si el correo existe). Cada intento queda en la bitácora; 5 fallos por minuto por IP o por usuario dan 429. "
                          "Roles posibles en la respuesta: MANDO, ANALISTA, ADMIN_DATOS."),
             responses=respuestas(401, 422, 429, r401="Correo o contraseña incorrectos (o usuario inactivo)."))
def login(datos: LoginEntrada, request: Request, db: Annotated[Session, Depends(get_db)]) -> TokenSalida:
    usuario = db.scalar(select(Usuario).where(Usuario.correo == datos.correo.strip().lower()))
    ip = _ip(request)
    _exigir_cupo(db, ip, usuario.id_usuario if usuario else None)
    # siempre se verifica un hash, exista o no el correo, para no revelar qué usuarios existen
    correcta = verificar_password(datos.password, usuario.hash_password if usuario else HASH_FALSO)
    if usuario is None or not usuario.activo or not correcta:
        # un correo inexistente queda sin id_usuario: solo cuenta por IP y no se guarda el correo escrito
        _registrar(db, "LOGIN_FALLIDO", "/v1/auth/login", 401, ip, usuario.id_usuario if usuario else None)
        raise ErrorNegocio(401, "Correo o contraseña incorrectos.")
    salida = _salida(db, usuario)
    _registrar(db, "LOGIN", "/v1/auth/login", 200, ip, usuario.id_usuario)
    return TokenSalida(access_token=crear_token(usuario.id_usuario, salida.rol),
                       expires_in=MINUTOS_SESION * 60, usuario=salida)


@router.get("/me", response_model=UsuarioSalida, summary="Usuario de la sesión actual",
            description="Devuelve id, correo, nombre y rol del usuario del token. Cualquier rol (MANDO, ANALISTA, ADMIN_DATOS). El rol se lee de la base en cada petición.",
            responses=respuestas(401))
def yo(usuario: Annotated[Usuario, Depends(usuario_actual)], db: Annotated[Session, Depends(get_db)]) -> UsuarioSalida:
    return _salida(db, usuario)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Cerrar sesión (revoca los tokens)",
             description="Revoca todos los tokens del usuario emitidos hasta este momento, incluido el de esta petición. Cualquier rol. Sin cuerpo de respuesta.",
             responses=respuestas(401))
def logout(request: Request, usuario: Annotated[Usuario, Depends(usuario_actual)], db: Annotated[Session, Depends(get_db)]) -> None:
    """Revoca todos los tokens del usuario emitidos hasta ahora (R14)."""
    _registrar(db, "LOGOUT", "/v1/auth/logout", 204, _ip(request), usuario.id_usuario)


@router.post("/cambiar-password", status_code=status.HTTP_204_NO_CONTENT, summary="Cambiar la contraseña propia",
             description=("Cambia la contraseña del usuario de la sesión (cualquier rol). Exige la actual; la nueva debe tener al menos 8 caracteres y ser distinta. "
                          "Revoca los tokens anteriores: hay que iniciar sesión de nuevo. Limitado a 5 fallos por minuto."),
             responses=respuestas(401, 422, 429, r422="Contraseña actual incorrecta, nueva igual a la actual o datos inválidos."))
def cambiar_password(datos: CambiarPasswordEntrada, request: Request, usuario: Annotated[Usuario, Depends(usuario_actual)],
                     db: Annotated[Session, Depends(get_db)]) -> None:
    """Cambia la contraseña propia y revoca los tokens anteriores, también el de esta petición (R13, R14)."""
    ip = _ip(request)
    _exigir_cupo(db, ip, usuario.id_usuario)
    if not verificar_password(datos.password_actual, usuario.hash_password):
        _registrar(db, "CAMBIO_PASSWORD_FALLIDO", "/v1/auth/cambiar-password", 422, ip, usuario.id_usuario)
        raise ErrorNegocio(422, "La contraseña actual no es correcta.")
    if datos.password_nueva == datos.password_actual:
        raise ErrorNegocio(422, "La contraseña nueva debe ser distinta de la actual.")
    usuario.hash_password = hash_password(datos.password_nueva)
    db.add(BitacoraAuditoria(id_usuario=usuario.id_usuario, accion="CAMBIO_PASSWORD", endpoint="/v1/auth/cambiar-password",
                             metodo_http="POST", codigo_respuesta=204, ip_origen=ip))
    db.commit()
