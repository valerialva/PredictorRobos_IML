import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .db import engine
from .deps import registrar_manejadores
from .docs_api import ErrorSalida
from .routers import accidentes, auth, colonias, importar, modelos, riesgo, tipos_robo

DESCRIPCION = """
API de **Riesgo Robos en León**: estima un índice de riesgo (0 a 100) de robos reportados por colonia y periodo,
con ranking, mapa y un módulo CRUD de accidentes (robos reportados).

**Autenticación.** Llame a `POST /v1/auth/login`, copie el `access_token` y péguelo en **Authorize**
(esquema Bearer). Todas las rutas exigen token salvo `/v1/auth/login` y `/health`.

**Roles.** `MANDO` consulta; `ANALISTA` además crea, modifica, importa CSV y ve historial;
`ADMIN_DATOS` además elimina, restaura, ve eliminados, administra colonias y activa modelos.

**Uso responsable.** El índice es una prioridad relativa entre colonias, no una probabilidad; los datos son
denuncias (hay subregistro). Nunca se captura ni se muestra calle ni datos personales.

**Errores.** Todo error responde `{"detail": "mensaje en español"}` con 401 (sin sesión), 403 (sin permiso),
404, 409 (conflicto), 413, 415, 422 (datos inválidos) o 429 (demasiados intentos de login).
"""

TAGS = [
    {"name": "Autenticación", "description": "Inicio y cierre de sesión (JWT de 30 min) y cambio de contraseña."},
    {"name": "Colonias", "description": "Catálogo de colonias; las altas, cambios y bajas son de ADMIN_DATOS."},
    {"name": "Catálogos", "description": "Catálogos cerrados de solo lectura (tipos de robo)."},
    {"name": "Accidentes", "description": "CRUD de accidentes (robos reportados) con borrado lógico, restauración e historial."},
    {"name": "Importación CSV", "description": "Carga masiva de accidentes desde CSV y consulta de lotes."},
    {"name": "Riesgo", "description": "Ranking, mapa y detalle del riesgo estimado por el modelo activo."},
    {"name": "Incidencia", "description": "Histórico real de accidentes vigentes, agregado por periodo."},
    {"name": "Modelos", "description": "Modelo activo, juegos de versiones y su activación (ADMIN_DATOS)."},
    {"name": "Sistema", "description": "Estado del servicio."},
]

# SC-013: Swagger (/docs, /redoc) y /openapi.json solo con ENTORNO=desarrollo; sin la variable (producción) no existen.
DOCS_ACTIVOS = os.environ.get("ENTORNO", "produccion") == "desarrollo"

app = FastAPI(
    title="Riesgo Robos en León",
    description=DESCRIPCION,
    version="1.0.0",
    openapi_tags=TAGS,
    docs_url="/docs" if DOCS_ACTIVOS else None,
    redoc_url="/redoc" if DOCS_ACTIVOS else None,
    openapi_url="/openapi.json" if DOCS_ACTIVOS else None,
)
registrar_manejadores(app)


@app.middleware("http")
async def cabeceras_seguridad(request: Request, call_next):  # type: ignore[no-untyped-def]
    respuesta = await call_next(request)
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    return respuesta

# CORS: orígenes explícitos (nunca "*" con credenciales). CORS_ORIGINS = lista separada por comas.
ORIGENES = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:8080,http://localhost:8000").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENES,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

# nginx quita /api: el navegador ve /api/v1/..., la API recibe /v1/...
# Solo /auth/login y /health son públicos; el resto exige token (ver deps.usuario_actual y requerir).
for modulo in (auth, colonias, tipos_robo, accidentes, importar, riesgo, modelos):
    app.include_router(modulo.router, prefix="/v1")


@app.get(
    "/health",
    tags=["Sistema"],
    summary="Estado del servicio",
    description="Comprueba que la API responde y que la base de datos acepta consultas. Público: no exige token.",
    responses={503: {"model": ErrorSalida, "description": "La base de datos no responde."}},
)
def health() -> dict[str, str]:
    try:
        with engine.connect() as conexion:
            conexion.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail={"status": "error", "db": "error"})
    return {"status": "ok", "db": "ok", "version": "0.1"}
