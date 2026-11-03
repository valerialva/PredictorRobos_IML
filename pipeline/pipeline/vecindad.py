"""Variables de vecindad (SC-008, D26): lo que pasó en las colonias cercanas, con el mismo origen t-h que las variables de la colonia.

Recibe `granularidad` (dia | semana ISO; config.GRANULARIDADES). Los vecinos son las `K_VECINOS` colonias más cercanas por distancia
haversine entre sus puntos (latitud, longitud); la colonia no es vecina de sí misma.
"""
import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree
from sqlalchemy import text

from . import config


def columnas(granularidad: str) -> list[str]:
    return [f"vec_suma_{w}" for w in config.VENTANAS[config.validar_granularidad(granularidad)]] + ["sin_vecinos"]


def leer_coordenadas(conexion) -> pd.DataFrame:
    """id_colonia, latitud y longitud de las colonias activas con punto, de la vista `v_colonia_vecindad` (pipeline_ml no lee `colonia`)."""
    return pd.read_sql(text("SELECT id_colonia, latitud, longitud FROM v_colonia_vecindad ORDER BY id_colonia"), conexion)


def vecinos(coordenadas: pd.DataFrame, k: int = config.K_VECINOS) -> dict[int, list[int]]:
    """Las `k` colonias más cercanas de cada una (de la más cercana a la más lejana; el empate lo rompe el id). `coordenadas`: id_colonia, latitud, longitud."""
    ids = coordenadas["id_colonia"].to_numpy()
    radianes = np.radians(coordenadas[["latitud", "longitud"]].to_numpy(dtype=float))
    distancia, indice = BallTree(radianes, metric="haversine").query(radianes, k=min(k + 1, len(ids)))
    salida = {}
    for i, colonia in enumerate(ids):
        pares = sorted((round(float(d), 9), int(ids[j])) for d, j in zip(distancia[i], indice[i]) if ids[j] != colonia)
        salida[int(colonia)] = [c for _, c in pares[:k]]
    return salida


def agregar_vecindad(variables: pd.DataFrame, panel: pd.DataFrame, granularidad: str, vecinos: dict[int, list[int]], pasos: int = 1) -> pd.DataFrame:
    """Agrega `vec_suma_w` (suma de los conteos de los vecinos en los w periodos que terminan en el origen t-`pasos`; sin historia, `NaN`) y
    `sin_vecinos` (1 si la colonia no tiene vecinos conocidos: su suma vale 0). El panel debe traer la malla completa de periodos."""
    g = config.validar_granularidad(granularidad)
    ancho = panel.pivot(index="periodo", columns="id_colonia", values="robos").sort_index().fillna(0)
    colonias = list(ancho.columns)
    posicion = {c: i for i, c in enumerate(colonias)}
    cercania = np.zeros((len(colonias), len(colonias)))
    for colonia, cercanas in vecinos.items():
        for otra in cercanas:
            if colonia in posicion and otra in posicion:
                cercania[posicion[colonia], posicion[otra]] = 1
    salida = variables.copy()
    for w in config.VENTANAS[g]:
        suma = ancho.rolling(w, min_periods=w).sum().shift(pasos)  # termina en el origen
        sin_historia = suma.isna().any(axis=1)  # todas las colonias comparten la malla de periodos
        de_vecinos = pd.DataFrame(suma.fillna(0).to_numpy() @ cercania.T, index=suma.index, columns=colonias).where(~sin_historia)
        salida = salida.join(de_vecinos.stack().rename(f"vec_suma_{w}"), on=["periodo", "id_colonia"])
    sin_vecinos = pd.Series((cercania.sum(axis=1) == 0).astype("int64"), index=colonias)
    salida["sin_vecinos"] = salida["id_colonia"].map(sin_vecinos).fillna(1).astype("int64")
    return salida
