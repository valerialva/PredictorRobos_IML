"""Dependencias comunes, errores de negocio y manejadores de error en español."""
from collections.abc import Iterator

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import engine
from .models import Usuario


class ErrorNegocio(Exception):
    """Error de regla de negocio: 404, 409 o 422 con mensaje en español."""

    def __init__(self, status: int, mensaje: str) -> None:
        self.status = status
        self.mensaje = mensaje


def get_db() -> Iterator[Session]:
    with Session(engine) as sesion:
        yield sesion


def usuario_actual(db: Session = Depends(get_db)) -> Usuario:
    # TODO(JWT): reemplazar por el usuario del token. Mientras tanto, usuario seed fijo
    # para poder escribir historial_robo (id_usuario NOT NULL).
    usuario = db.scalar(select(Usuario).where(Usuario.correo == "admin@ejemplo.mx"))
    if usuario is None:
        raise ErrorNegocio(503, "Falta el usuario de desarrollo; corre `python -m app.seed`.")
    return usuario


def _mensaje_validacion(err: dict) -> str:
    campo = str(err["loc"][-1]) if len(err["loc"]) > 1 else ""
    tipo, msg = err["type"], err["msg"].removeprefix("Value error, ")
    if tipo == "extra_forbidden":
        return f"Campo no permitido: {campo}."
    if tipo == "missing":
        return f"Campo obligatorio: {campo}."
    if tipo == "literal_error":
        return f"{campo}: valor no permitido (se esperaba {err['ctx']['expected']})."
    return f"{campo}: {msg}" if campo else msg


def registrar_manejadores(app: FastAPI) -> None:
    @app.exception_handler(ErrorNegocio)
    async def _negocio(_: Request, exc: ErrorNegocio) -> JSONResponse:
        return JSONResponse({"detail": exc.mensaje}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": " ".join(_mensaje_validacion(e) for e in exc.errors())}, status_code=422)

    @app.exception_handler(IntegrityError)
    async def _integridad(_: Request, __: IntegrityError) -> JSONResponse:
        # red de seguridad: los CHECK/UNIQUE/FK de la BD son la última defensa
        return JSONResponse({"detail": "El dato entra en conflicto con registros existentes."}, status_code=409)
