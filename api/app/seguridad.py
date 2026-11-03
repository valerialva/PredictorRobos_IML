"""Contraseñas (scrypt, stdlib) y tokens de sesión (JWT HS256 con PyJWT)."""
import base64
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt

ALGORITMO = "HS256"
MINUTOS_SESION = 30  # A5: el token expira a los 30 minutos; no hay refresco
_N, _R, _P = 2**14, 8, 1


def _secreto() -> str:
    secreto = os.environ.get("JWT_SECRET", "")
    if len(secreto) < 32:  # sin clave no se arranca: nunca se firma con un valor por defecto
        raise RuntimeError("Defina JWT_SECRET (mínimo 32 caracteres) en el entorno; ver CLAUDE.md.")
    return secreto


SECRETO = _secreto()


def hash_password(password: str) -> str:
    sal = os.urandom(16)
    h = hashlib.scrypt(password.encode(), salt=sal, n=_N, r=_R, p=_P)
    return f"scrypt${_N}${_R}${_P}${base64.b64encode(sal).decode()}${base64.b64encode(h).decode()}"


def verificar_password(password: str, guardado: str) -> bool:
    """Compara en tiempo constante contra `scrypt$N$r$p$sal$hash`; formato inválido = False."""
    try:
        esquema, n, r, p, sal, esperado = guardado.split("$")
        if esquema != "scrypt":
            return False
        h = hashlib.scrypt(password.encode(), salt=base64.b64decode(sal), n=int(n), r=int(r), p=int(p))
        return hmac.compare_digest(h, base64.b64decode(esperado))
    except (ValueError, TypeError):
        return False


# Para gastar el mismo tiempo cuando el correo no existe y no revelar qué usuarios hay.
HASH_FALSO = hash_password("sin-usuario")


def crear_token(id_usuario: int, rol: str) -> str:
    ahora = datetime.now(timezone.utc)
    # `emi` = iat con fracción: `iat` va en segundos enteros y no distingue un login justo después de cerrar sesión (R14)
    claims = {"sub": str(id_usuario), "rol": rol, "iat": ahora, "emi": ahora.timestamp(), "exp": ahora + timedelta(minutes=MINUTOS_SESION)}
    return jwt.encode(claims, SECRETO, algorithm=ALGORITMO)


def leer_token(token: str) -> dict:
    """Valida firma, algoritmo y expiración; lanza jwt.PyJWTError si algo falla."""
    return jwt.decode(token, SECRETO, algorithms=[ALGORITMO], options={"require": ["exp", "sub"]})
