"""Gobierno de activar un modelo (SC-008 L7, cierra SC-004).

La unidad es el juego de versiones de una corrida de `predecir` (`corrida_pipeline.resultado.versiones`): se activa completo o no se activa.
Solo ADMIN_DATOS activa, con motivo; cada activación queda en `activacion_modelo` y en `bitacora_auditoria`. `pipeline_ml` ya no puede activar.
Nunca se exponen hiperparámetros ni variables (solo metadatos y métricas resumidas).
"""
import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..deps import ADMIN_DATOS, ANALISTA, ErrorNegocio, get_db, requerir
from ..docs_api import respuestas
from ..models import BitacoraAuditoria, Usuario
from ..schemas import ActivacionesSalida, ActivacionSalida, ActivarEntrada, JuegoSalida, JuegosSalida, VersionJuego
from .auth import _ip
from .riesgo import _resumen_de_metricas

router = APIRouter(prefix="/modelos", tags=["Modelos"])
Sesion = Annotated[Session, Depends(get_db)]
CAMPOS = "id_version_modelo, granularidad, nombre_algoritmo, version, horizonte_min, horizonte_max, entrenado_en, fecha_corte_datos, es_activa, metricas_prueba"


def _versiones_de(resultado: dict[str, Any] | None) -> list[int]:
    """Las versiones que creó una corrida de `predecir`: `versiones`, o la única `id_version_modelo` de las corridas anteriores."""
    resultado = resultado or {}
    return [int(i) for i in resultado.get("versiones") or ([resultado["id_version_modelo"]] if "id_version_modelo" in resultado else [])]


def _grupo(v: dict[str, Any]) -> tuple[int, int]:
    """Las versiones sin grupo son de un solo paso (1, 1)."""
    return (v["horizonte_min"] or 1, v["horizonte_max"] or 1)


def _etiqueta(v: dict[str, Any]) -> dict[str, Any]:
    return {k: v[k] for k in ("id_version_modelo", "granularidad", "version", "horizonte_min", "horizonte_max")}


def _revisar_cobertura(versiones: list[dict[str, Any]]) -> None:
    """Por granularidad, los grupos deben empezar en 1 y seguir sin hueco ni traslape."""
    for g in sorted({v["granularidad"] for v in versiones}):
        grupos = sorted(_grupo(v) for v in versiones if v["granularidad"] == g)
        siguiente = 1
        for a, b in grupos:
            if a < siguiente:
                raise ErrorNegocio(409, f"Los grupos de horizonte de {g.lower()} se traslapan (el grupo {a}-{b} empieza antes de {siguiente}).")
            if a > siguiente:
                raise ErrorNegocio(409, f"Los grupos de horizonte de {g.lower()} tienen un hueco: faltan los pasos {siguiente} a {a - 1}.")
            siguiente = b + 1


def _juegos(db: Session, limite: int) -> JuegosSalida:
    corridas = db.execute(text("SELECT id_corrida, terminada_en, corte, resultado FROM corrida_pipeline WHERE modulo = 'PREDECIR' AND estado = 'OK' "
                               "ORDER BY id_corrida DESC LIMIT :n"), {"n": limite}).mappings().all()
    ids = sorted({i for c in corridas for i in _versiones_de(c["resultado"])})
    por_id = {v["id_version_modelo"]: v for v in db.execute(
        text(f"SELECT {CAMPOS} FROM version_modelo WHERE id_version_modelo = ANY(:ids)"), {"ids": ids}).mappings()}
    juegos = []
    for c in corridas:
        pedidas = _versiones_de(c["resultado"])
        encontradas = [por_id[i] for i in pedidas if i in por_id]
        juegos.append(JuegoSalida(
            id_corrida=c["id_corrida"], corrida_en=c["terminada_en"], corte=c["corte"],
            activo=bool(encontradas) and len(encontradas) == len(pedidas) and all(v["es_activa"] for v in encontradas),
            versiones_faltantes=[i for i in pedidas if i not in por_id],
            versiones=[VersionJuego(**{**v, "granularidad": v["granularidad"].lower(), "modelo": v["nombre_algoritmo"],
                                       "metricas_prueba": _resumen_de_metricas(v["metricas_prueba"])}) for v in encontradas]))
    return JuegosSalida(juegos=juegos)


@router.get("", response_model=JuegosSalida, summary="Listar juegos de versiones de modelo",
            description="Juegos de versiones (una corrida de `predecir` crea un juego: una versión por granularidad y grupo de horizonte) con sus métricas de prueba y si están activos. Solo ANALISTA y ADMIN_DATOS.",
            responses=respuestas(401, 403, 422))
def listar(db: Sesion, _: Annotated[Usuario, Depends(requerir(ANALISTA, ADMIN_DATOS))], limite: Annotated[int, Query(ge=1, le=100)] = 20) -> JuegosSalida:
    return _juegos(db, limite)


@router.post("/activar", response_model=JuegosSalida, summary="Activar el juego de versiones de una corrida",
             description=("Hace activo el juego completo de una corrida (reemplaza a las versiones activas previas) y deja constancia de quién, cuándo y por qué. Solo ADMIN_DATOS; "
                          "el motivo exige al menos 10 caracteres. No activa nada si falta una versión del juego, si alguna no tiene la prueba medida o si los grupos de horizonte tienen huecos o se traslapan."),
             responses=respuestas(401, 403, 404, 409, 422, r404="No existe la corrida (o no terminó bien).",
                                  r409="La corrida no tiene versiones, el juego está incompleto o sin prueba medida, los horizontes no son continuos, o ya es el modelo activo."))
def activar(entrada: ActivarEntrada, request: Request, db: Sesion, usuario: Annotated[Usuario, Depends(requerir(ADMIN_DATOS))]) -> JuegosSalida:
    corrida = db.execute(text("SELECT id_corrida, resultado FROM corrida_pipeline WHERE id_corrida = :i AND modulo = 'PREDECIR' AND estado = 'OK'"),
                         {"i": entrada.id_corrida}).mappings().first()
    if corrida is None:
        raise ErrorNegocio(404, f"No existe la corrida de predicción {entrada.id_corrida} (o no terminó bien).")
    ids = _versiones_de(corrida["resultado"])
    if not ids:
        raise ErrorNegocio(409, f"La corrida {entrada.id_corrida} no tiene versiones de modelo que activar.")
    versiones = [dict(v) for v in db.execute(text(f"SELECT {CAMPOS} FROM version_modelo WHERE id_version_modelo = ANY(:ids) FOR UPDATE"), {"ids": ids}).mappings()]
    faltan = sorted(set(ids) - {v["id_version_modelo"] for v in versiones})
    if faltan:
        raise ErrorNegocio(409, f"Falta una versión del juego: {', '.join(map(str, faltan))}. No se activa nada.")
    sin_prueba = [v["version"] for v in versiones if v["metricas_prueba"] is None or v["granularidad"] is None]
    if sin_prueba:
        raise ErrorNegocio(409, f"Estas versiones no tienen la prueba medida o no tienen granularidad: {', '.join(sin_prueba)}. No se activa nada.")
    _revisar_cobertura(versiones)
    granularidades = sorted({v["granularidad"] for v in versiones})
    previas = [dict(v) for v in db.execute(text(f"SELECT {CAMPOS} FROM version_modelo WHERE es_activa AND granularidad = ANY(:g) FOR UPDATE"),
                                           {"g": granularidades}).mappings()]
    if {v["id_version_modelo"] for v in previas} == set(ids):
        raise ErrorNegocio(409, "Ese juego ya es el modelo activo.")
    db.execute(text("UPDATE version_modelo SET es_activa = false WHERE es_activa AND granularidad = ANY(:g)"), {"g": granularidades})  # el índice único va primero
    db.execute(text("UPDATE version_modelo SET es_activa = true WHERE id_version_modelo = ANY(:ids)"), {"ids": ids})
    db.execute(text("INSERT INTO activacion_modelo (id_corrida, id_usuario, motivo, versiones_activadas, versiones_previas) "
                    "VALUES (:c, :u, :m, CAST(:a AS jsonb), CAST(:p AS jsonb))"),
               {"c": entrada.id_corrida, "u": usuario.id_usuario, "m": entrada.motivo, "a": json.dumps([_etiqueta(v) for v in versiones]),
                "p": json.dumps([_etiqueta(v) for v in previas])})
    db.add(BitacoraAuditoria(id_usuario=usuario.id_usuario, accion="ACTIVAR_MODELO", endpoint="/v1/modelos/activar", metodo_http="POST",
                             codigo_respuesta=200, ip_origen=_ip(request)))
    db.commit()
    return JuegosSalida(juegos=[j for j in _juegos(db, 100).juegos if j.id_corrida == entrada.id_corrida])  # el juego activado, como en GET /modelos


@router.get("/activaciones", response_model=ActivacionesSalida, summary="Historial de activaciones de modelo",
            description="Quién activó qué juego de versiones, cuándo y con qué motivo, con las versiones activadas y las que había antes; la más reciente primero. Solo ADMIN_DATOS.",
            responses=respuestas(401, 403, 422))
def activaciones(db: Sesion, _: Annotated[Usuario, Depends(requerir(ADMIN_DATOS))], limite: Annotated[int, Query(ge=1, le=200)] = 50) -> ActivacionesSalida:
    filas = db.execute(text("SELECT a.id_activacion, a.id_corrida, a.activada_en, u.correo, a.motivo, a.versiones_activadas, a.versiones_previas "
                            "FROM activacion_modelo a JOIN usuario u ON u.id_usuario = a.id_usuario ORDER BY a.id_activacion DESC LIMIT :n"),
                      {"n": limite}).mappings().all()
    return ActivacionesSalida(activaciones=[ActivacionSalida(**f) for f in filas])
