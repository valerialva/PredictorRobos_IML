from fastapi import FastAPI, HTTPException
from sqlalchemy import text

from .db import engine
from .deps import registrar_manejadores
from .routers import accidentes, auth, colonias, importar, modelos, riesgo, tipos_robo

app = FastAPI(title="Riesgo Robos en León")
registrar_manejadores(app)

# nginx quita /api: el navegador ve /api/v1/..., la API recibe /v1/...
# Solo /auth/login y /health son públicos; el resto exige token (ver deps.usuario_actual y requerir).
for modulo in (auth, colonias, tipos_robo, accidentes, importar, riesgo, modelos):
    app.include_router(modulo.router, prefix="/v1")


@app.get("/health")
def health() -> dict[str, str]:
    try:
        with engine.connect() as conexion:
            conexion.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail={"status": "error", "db": "error"})
    return {"status": "ok", "db": "ok", "version": "0.1"}
