from fastapi import FastAPI, HTTPException
from sqlalchemy import text

from .db import engine

app = FastAPI(title="Riesgo Robos en León")


@app.get("/health")
def health() -> dict[str, str]:
    try:
        with engine.connect() as conexion:
            conexion.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail={"status": "error", "db": "error"})
    return {"status": "ok", "db": "ok", "version": "0.1"}
