"""Dependencias comunes, errores de negocio y manejadores de error en español."""
from collections.abc import Callable, Iterator
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from .db import engine
from .models import BitacoraAuditoria, Rol, Usuario
from .seguridad import leer_token

MANDO, ANALISTA, ADMIN_DATOS = "MANDO", "ANALISTA", "ADMIN_DATOS"
# Acciones de bitacora_auditoria que invalidan los tokens emitidos antes (R14): no hace falta tabla ni migración.
ACCIONES_REVOCAN = ("LOGOUT", "CAMBIO_PASSWORD")


class ErrorNegocio(Exception):
    """Error de regla de negocio: 404, 409 o 422 con mensaje en español."""

    def __init__(self, status: int, mensaje: str) -> None:
        self.status = status
        self.mensaje = mensaje


def get_db() -> Iterator[Session]:
    with Session(engine) as sesion:
        yield sesion


_esquema = HTTPBearer(auto_error=False, description="Token que entrega POST /v1/auth/login")
_SESION_INVALIDA = "Sesión no válida; inicie sesión de nuevo."


def usuario_actual(
    db: Annotated[Session, Depends(get_db)],
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_esquema)],
) -> Usuario:
    """Usuario del token Bearer. Sin token, token inválido/vencido o usuario inactivo: 401."""
    if credenciales is None:
        raise ErrorNegocio(401, "Inicie sesión para continuar.")
    try:
        claims = leer_token(credenciales.credentials)
        id_usuario = int(claims["sub"])
    except jwt.ExpiredSignatureError:
        raise ErrorNegocio(401, "La sesión expiró; inicie sesión de nuevo.")
    except (jwt.PyJWTError, ValueError):
        raise ErrorNegocio(401, _SESION_INVALIDA)
    usuario = db.get(Usuario, id_usuario)
    if usuario is None or not usuario.activo:
        raise ErrorNegocio(401, _SESION_INVALIDA)
    revocado_en = db.scalar(select(func.max(BitacoraAuditoria.ocurrido_en)).where(
        BitacoraAuditoria.id_usuario == id_usuario, BitacoraAuditoria.accion.in_(ACCIONES_REVOCAN)))
    # ponytail: consulta por petición sin índice; la bitácora es chica. Con volumen, índice (id_usuario, accion) en una migración.
    if revocado_en is not None and revocado_en.timestamp() > claims.get("emi", claims.get("iat", 0)):
        raise ErrorNegocio(401, _SESION_INVALIDA)
    return usuario


def rol_de(db: Session, usuario: Usuario) -> str:
    """El rol sale de la BD, no del token: un cambio de rol o una baja aplica de inmediato."""
    return db.scalars(select(Rol.nombre).where(Rol.id_rol == usuario.id_rol)).one()


def exigir_rol(db: Session, usuario: Usuario, *roles: str) -> None:
    if rol_de(db, usuario) not in roles:
        raise ErrorNegocio(403, "Su rol no tiene permiso para esta operación.")


def requerir(*roles: str) -> Callable[..., Usuario]:
    """Dependencia: usuario autenticado cuyo rol está en `roles` (401 sin sesión, 403 sin permiso)."""
    def dependencia(
        usuario: Annotated[Usuario, Depends(usuario_actual)], db: Annotated[Session, Depends(get_db)],
    ) -> Usuario:
        exigir_rol(db, usuario, *roles)
        return usuario
    return dependencia


def _mensaje_validacion(err: dict) -> str:
    campo = str(err["loc"][-1]) if len(err["loc"]) > 1 else ""
    tipo, msg = err["type"], err["msg"].removeprefix("Value error, ")
    if tipo == "extra_forbidden":
        return f"Campo no permitido: {campo}."
    if tipo == "missing":
        return f"Campo obligatorio: {campo}."
    if tipo == "literal_error":
        return f"{campo}: valor no permitido (se esperaba {err['ctx']['expected']})."
    # DEF-02: los errores de tipo y de largo de Pydantic salían en inglés
    ctx = err.get("ctx", {})
    sujeto = f"El campo {campo}" if campo else "El valor"
    if tipo in ("int_parsing", "int_type", "int_from_float"):
        return f"{sujeto} debe ser un número entero."
    if tipo in ("float_parsing", "float_type"):
        return f"{sujeto} debe ser un número."
    if tipo in ("date_parsing", "date_type", "date_from_datetime_parsing"):
        return f"{sujeto} debe ser una fecha válida (AAAA-MM-DD)."
    if tipo == "string_too_short":
        return f"{sujeto} debe tener al menos {ctx.get('min_length')} caracteres."
    if tipo == "string_too_long":
        return f"{sujeto} debe tener como máximo {ctx.get('max_length')} caracteres."
    limites = {"greater_than_equal": ("ge", "al menos"), "greater_than": ("gt", "mayor que"),
               "less_than_equal": ("le", "como máximo"), "less_than": ("lt", "menor que")}
    if tipo in limites:
        clave, texto = limites[tipo]
        return f"{sujeto} debe ser {texto} {ctx.get(clave)}."
    if tipo == "json_invalid":
        return "El cuerpo de la petición no es un JSON válido."
    return f"{campo}: {msg}" if campo else msg


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorNegocio)
    async def _negocio(_: Request, exc: ErrorNegocio) -> JSONResponse:
        return JSONResponse({"detail": exc.mensaje}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": " ".join(_mensaje_validacion(e) for e in exc.errors())}, status_code=422)

    @app.exception_handler(DataError)
    async def _fuera_de_rango(_: Request, __: DataError) -> JSONResponse:
        # DEF-01: un id fuera del rango de la columna (p. ej. smallint) daba 500; es un dato inválido
        return JSONResponse({"detail": "Un valor numérico está fuera del rango permitido."}, status_code=422)

    @app.exception_handler(IntegrityError)
    async def _integridad(_: Request, __: IntegrityError) -> JSONResponse:
        # red de seguridad: los CHECK/UNIQUE/FK de la BD son la última defensa
        return JSONResponse({"detail": "El dato entra en conflicto con registros existentes."}, status_code=409)
