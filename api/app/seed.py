"""Datos de ejemplo idempotentes: `docker compose exec api python -m app.seed`.

Todo es ficticio (tomado del prototipo, sin calle). Las coordenadas son aproximadas,
no cartografía validada. Se puede correr varias veces: cada insert usa ON CONFLICT DO NOTHING.
"""
import hashlib
import os
import sys
from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .db import engine
from .models import Colonia, LoteCarga, Rol, RoboReportado, TipoRobo, Usuario
from .seguridad import hash_password



def _password() -> str:
    """R13: sin contraseña por defecto; el seed no corre sin SEED_PASSWORD (mínimo 8 caracteres, y no el valor histórico)."""
    valor = os.environ.get("SEED_PASSWORD", "")
    if len(valor) < 8 or valor == "dev-cambiar":
        raise SystemExit("Defina SEED_PASSWORD (mínimo 8 caracteres, distinta de «dev-cambiar») para crear los usuarios de ejemplo.")
    return valor


LOTE_ARCHIVO = "muestra_fiscalia_ejemplo.csv"

TIPOS = [
    ("CASA_HABITACION", "ROBO A CASA HABITACIÓN"), ("MOTOCICLETA", "ROBO A MOTOCICLETA"),
    ("NEGOCIO", "ROBO A NEGOCIO"), ("TRANSEUNTE", "ROBO A TRANSEÚNTE"),
    ("AUTOPARTES", "ROBO DE AUTOPARTES"), ("VEHICULO", "ROBO DE VEHÍCULO"),
    ("DIVERSOS", "ROBOS DIVERSOS"),
]
ROLES = [
    ("MANDO", "Solo consulta"),
    ("ANALISTA", "Consulta, crea, modifica y ve historial"),
    ("ADMIN_DATOS", "Además elimina, restaura y ve eliminados"),
]
USUARIOS = [
    ("mando@ejemplo.mx", "Mando Ejemplo", "MANDO"),
    ("analista@ejemplo.mx", "Analista Ejemplo", "ANALISTA"),
    ("admin@ejemplo.mx", "Admin Datos Ejemplo", "ADMIN_DATOS"),
]
# (nombre_oficial, nombre_normalizado, lat, lon) aproximados
COLONIAS = [
    ("Centro Histórico", "centro historico", 21.1220, -101.6820),
    ("San Miguel", "san miguel", 21.1180, -101.6650),
    ("El Coecillo", "el coecillo", 21.1290, -101.6900),
    ("Las Joyas", "las joyas", 21.1620, -101.6430),
    ("10 de Mayo", "10 de mayo", 21.0960, -101.6580),
    ("León I", "leon i", 21.1050, -101.6950),
    ("Campestre", "campestre", 21.1400, -101.6900),
    ("Piletas", "piletas", 21.1100, -101.6400),
    ("San Juan Bosco", "san juan bosco", 21.1300, -101.6250),
    ("Jardines de Jerez", "jardines de jerez", 21.1500, -101.7050),
    ("Valle de Señora", "valle de senora", 21.1450, -101.6300),
    ("San Jerónimo", "san jeronimo", 21.1250, -101.7100),
]
MESES = {"Enero": 1, "Abril": 4, "Agosto": 8, "Septiembre": 9, "Octubre": 10}
# (tipo, dia, mes, anio, colonia normalizada, forma_accion) — filas 1..12 del lote
ROBOS = [
    ("DIVERSOS", 5, "Septiembre", 2024, "valle de senora", "SIN_VIOLENCIA"),
    ("NEGOCIO", 19, "Septiembre", 2024, "san jeronimo", "CON_VIOLENCIA"),
    ("TRANSEUNTE", 14, "Octubre", 2024, "centro historico", "CON_VIOLENCIA"),
    ("AUTOPARTES", 18, "Octubre", 2024, "san miguel", "SIN_VIOLENCIA"),
    ("NEGOCIO", 22, "Octubre", 2024, "el coecillo", "CON_VIOLENCIA"),
    ("VEHICULO", 25, "Octubre", 2024, "las joyas", "SIN_VIOLENCIA"),
    ("CASA_HABITACION", 28, "Octubre", 2024, "10 de mayo", "SIN_VIOLENCIA"),
    ("MOTOCICLETA", 30, "Octubre", 2024, "leon i", "CON_VIOLENCIA"),
    ("AUTOPARTES", 12, "Agosto", 2023, "campestre", "SIN_VIOLENCIA"),
    ("TRANSEUNTE", 26, "Agosto", 2023, "piletas", "CON_VIOLENCIA"),
    ("CASA_HABITACION", 10, "Abril", 2022, "san juan bosco", "SIN_VIOLENCIA"),
    ("VEHICULO", 15, "Enero", 2021, "jardines de jerez", "CON_VIOLENCIA"),
]


def main() -> None:
    password = _password()  # falla antes de tocar la base
    solo_usuarios = "--usuarios" in sys.argv
    with Session(engine) as s, s.begin():
        def ignorar(modelo, filas):
            s.execute(insert(modelo).values(filas).on_conflict_do_nothing())

        ignorar(Rol, [{"nombre": n, "descripcion": d} for n, d in ROLES])
        if not solo_usuarios:  # con --usuarios, catálogos y registros reales vienen de app.cargar_demo
            ignorar(TipoRobo, [{"clave": c, "nombre": n} for c, n in TIPOS])
            ignorar(Colonia, [
                {"nombre_oficial": o, "nombre_normalizado": n, "latitud": la, "longitud": lo}
                for o, n, la, lo in COLONIAS
            ])

        roles = dict(s.execute(select(Rol.nombre, Rol.id_rol)).all())
        existentes = set(s.scalars(select(Usuario.correo)))
        nuevos = [  # el hash (scrypt, salt aleatorio) solo se calcula para usuarios nuevos
            {"correo": c, "nombre_completo": n, "id_rol": roles[r], "hash_password": hash_password(password)}
            for c, n, r in USUARIOS if c not in existentes
        ]
        if nuevos:
            ignorar(Usuario, nuevos)

        if solo_usuarios:
            return
        admin = s.scalar(select(Usuario.id_usuario).where(Usuario.correo == "admin@ejemplo.mx"))
        ignorar(LoteCarga, [{
            "id_usuario": admin, "tipo_carga": "FISCALIA", "nombre_archivo": LOTE_ARCHIVO,
            "hash_archivo": hashlib.sha256(LOTE_ARCHIVO.encode()).hexdigest(),
            "registros_leidos": len(ROBOS), "registros_validos": len(ROBOS),
            "registros_excluidos": 0, "estado": "PROCESADO",
        }])
        lote = s.scalar(select(LoteCarga.id_lote).where(LoteCarga.nombre_archivo == LOTE_ARCHIVO))

        tipos = dict(s.execute(select(TipoRobo.clave, TipoRobo.id_tipo_robo)).all())
        colonias = dict(s.execute(select(Colonia.nombre_normalizado, Colonia.id_colonia)).all())
        ignorar(RoboReportado, [{
            "id_lote": lote, "fila_origen": i, "id_tipo_robo": tipos[t], "id_colonia": colonias[c],
            "fecha_hecho": date(a, MESES[m], d), "forma_accion": f,
            "estado_colonia": "VALIDADA", "origen": "FISCALIA",
        } for i, (t, d, m, a, c, f) in enumerate(ROBOS, start=1)])


if __name__ == "__main__":
    main()
