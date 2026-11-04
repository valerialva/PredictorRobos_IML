"""Carga los datos reales ya procesados (sin calle ni usuarios) desde db/datos_demo/*.csv.gz.

Corre al arrancar `api`: `python -m app.cargar_demo`. Solo actúa si `robo_reportado` está vacía,
así que reiniciar no duplica nada. Requiere que `app.seed --usuarios` haya creado los usuarios
(`lote_carga.id_usuario` apunta a admin@ejemplo.mx).
"""
import gzip
import os
from pathlib import Path

import psycopg
from sqlalchemy.engine import make_url

DIRECTORIO = Path(os.environ.get("DEMO_DIR", "/app/db/datos_demo"))
# Orden por llaves foráneas.
TABLAS = ["tipo_robo", "colonia", "colonia_alias", "lote_carga", "version_modelo",
          "corrida_pipeline", "robo_reportado", "prediccion_riesgo"]


def main() -> None:
    if not DIRECTORIO.is_dir():
        print(f"Sin {DIRECTORIO}: no se cargan datos de ejemplo.")
        return
    url = make_url(os.environ["DATABASE_URL"]).set(drivername="postgresql")
    with psycopg.connect(url.render_as_string(hide_password=False)) as conn:
        if conn.execute("SELECT count(*) FROM robo_reportado").fetchone()[0]:
            print("La base ya tiene registros: no se cargan datos de ejemplo.")
            return
        for tabla in TABLAS:
            with gzip.open(DIRECTORIO / f"{tabla}.csv.gz", "rt", encoding="utf-8") as f:
                columnas = f.readline().strip()
                f.seek(0)
                with conn.cursor() as cur, cur.copy(
                    f"COPY {tabla} ({columnas}) FROM STDIN WITH (FORMAT csv, HEADER true)"
                ) as copia:
                    while bloque := f.read(1 << 20):
                        copia.write(bloque)
            serie = conn.execute("SELECT pg_get_serial_sequence(%s, %s)", (tabla, columnas.split(",")[0])).fetchone()[0]
            if serie:
                conn.execute(f"SELECT setval(%s, (SELECT max({columnas.split(',')[0]}) FROM {tabla}))", (serie,))
            print(f"{tabla}: cargada")
        # En el volcado el lote apunta al id de admin de la base de origen; en esta base es el admin del seed.
        conn.execute("UPDATE lote_carga SET id_usuario = (SELECT id_usuario FROM usuario WHERE correo = 'admin@ejemplo.mx')")


if __name__ == "__main__":
    main()
