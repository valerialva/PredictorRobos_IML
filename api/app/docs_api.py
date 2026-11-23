"""Documentación OpenAPI compartida: respuestas de error con ejemplo (los mensajes salen de deps.registrar_manejadores)."""
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ErrorSalida(BaseModel):
    """Cuerpo de todo error: un mensaje en español."""
    model_config = ConfigDict(json_schema_extra={"examples": [{"detail": "Mensaje del error en español."}]})
    detail: str = Field(examples=["No existe el accidente 999999."])


_TEXTOS = {
    400: "Petición mal formada.",
    401: "Sin sesión, token inválido, vencido o revocado, o credenciales incorrectas (login).",
    403: "El rol del usuario no tiene permiso para esta operación.",
    404: "El recurso solicitado no existe.",
    409: "Conflicto con el estado actual de los datos.",
    413: "El archivo supera el máximo permitido.",
    415: "Tipo de contenido no soportado.",
    422: "Datos inválidos: campo faltante, fuera de rango, no permitido o regla de negocio incumplida.",
    429: "Demasiados intentos; espere un minuto.",
}
_EJEMPLOS = {
    401: "Inicie sesión para continuar.",
    403: "Su rol no tiene permiso para esta operación.",
    404: "No existe el recurso solicitado.",
    409: "El dato entra en conflicto con registros existentes.",
    413: "El archivo pesa más de 1 MB; divídalo en archivos más chicos.",
    415: "Envíe el archivo como cuerpo de la petición con Content-Type: text/csv.",
    422: "Campo obligatorio: fecha_hecho.",
    429: "Demasiados intentos; espere un minuto e intente de nuevo.",
}


def respuestas(*codigos: int, **personalizados: str) -> dict[int | str, dict[str, Any]]:
    """`responses=` para un endpoint: cada código con su descripción y el esquema ErrorSalida.
    `personalizados` (p. ej. r404="...") reemplaza el texto de un código."""
    salida: dict[int | str, dict[str, Any]] = {}
    for c in codigos:
        texto = personalizados.get(f"r{c}", _TEXTOS[c])
        ejemplo = _EJEMPLOS.get(c, "Petición mal formada.")
        salida[c] = {"model": ErrorSalida, "description": texto,
                     "content": {"application/json": {"example": {"detail": ejemplo}}}}
    return salida
