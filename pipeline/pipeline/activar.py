"""Activa una versión de modelo: es_activa en verdadero para esa y en falso para las demás del mismo horizonte, en una sola transacción.

Hay una versión activa por horizonte (DIA y SEMANA): activar una de día no apaga la de semana.

Hoy no hay autenticación ni bitácora: quien pueda correr este comando con el rol pipeline_ml activa una versión (SC-004).
Uso: docker compose run --rm pipeline python -m pipeline.activar --version <id_version_modelo>
"""
import argparse

from sqlalchemy import text
from sqlalchemy.engine import Connection

from .db import crear_engine


def activar(conexion: Connection, id_version: int) -> None:
    """No confirma: quien la llama confirma o deshace. Falla (LookupError) si la versión no existe y (ValueError) si no tiene
    granularidad, sin tocar la activa."""
    fila = conexion.execute(text("SELECT granularidad FROM version_modelo WHERE id_version_modelo = :i"), {"i": id_version}).first()
    if fila is None:
        raise LookupError(f"no existe la versión de modelo {id_version}")
    if fila.granularidad is None:
        raise ValueError(f"la versión {id_version} no tiene granularidad (DIA o SEMANA): no se puede activar")
    # En dos sentencias: el índice único (una activa por horizonte) no admite dos activas del mismo horizonte ni un instante.
    conexion.execute(text("UPDATE version_modelo SET es_activa = false WHERE es_activa AND granularidad = :g"), {"g": fila.granularidad})
    conexion.execute(text("UPDATE version_modelo SET es_activa = true WHERE id_version_modelo = :i"), {"i": id_version})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", type=int, required=True, help="id_version_modelo que queda activa")
    args = parser.parse_args()
    with crear_engine().begin() as conexion:  # una transacción: confirma al salir bien y deshace si algo falla
        activar(conexion, args.version)
    print(f"versión {args.version} activa; las demás de su horizonte quedaron en falso")


if __name__ == "__main__":
    main()
