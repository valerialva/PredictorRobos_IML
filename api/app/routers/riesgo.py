"""Riesgo del modelo activo y series históricas (SC-005, diseño A5).

El riesgo sale de v_ranking_activo (solo la versión activa de cada horizonte) y las series de v_accidentes_activos (solo
vigentes, agregados por periodo): ningún endpoint expone calle ni registros individuales. `/modelos/activo` lee además
metadatos de version_modelo, historial_robo y lote_carga (nombre, fechas, métricas y cambios de datos; nunca hiperparámetros).
"""
from datetime import date, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..deps import ErrorNegocio, get_db, usuario_actual
from ..docs_api import respuestas
from ..schemas import (
    ColoniaRiesgo, ColoniaRiesgoDetalle, ConteoColonia, ConteoDia, ConteoTipo, GranularidadRiesgo, GranularidadSerie, MapaSalida, ModeloActivoSalida, ModelosActivosSalida,
    PuntoMapa, PuntoSerie, RangoFechas, RankingSalida, ResumenIncidenciaSalida, ResumenSalida, SerieSalida, VariableInfluyente,
)

router = APIRouter(dependencies=[Depends(usuario_actual)])
Sesion = Annotated[Session, Depends(get_db)]
GranularidadParam = Annotated[GranularidadRiesgo, Query(description="Granularidad del modelo activo: dia o semana")]
PasosParam = Annotated[int, Query(ge=1, description="Horizonte: periodos entre el último dato y el periodo predicho (1 a 70 en día, 1 a 10 en semana)")]
MAX_PASOS = {"dia": 70, "semana": 10}  # 70 días = 10 semanas (D25)
FechaParam = Annotated[date | None, Query(description="Por defecto, la fecha más reciente con predicciones")]

MAX_PUNTOS_SERIE = 2000
ADVERTENCIAS = [
    "Hay subregistro: los datos son denuncias a la Fiscalía; los robos que no se denuncian no aparecen y la tasa de denuncia cambia entre colonias.",
    "El índice (0 a 100) es una prioridad relativa entre colonias, no la probabilidad de sufrir un delito. Úselo como apoyo a la decisión, no como sustituto del criterio del mando.",
    "Los datos solo traen el día del hecho (sin hora) y no hay cartografía validada de colonias: el mapa es de puntos.",
]


# ---------- ayudas ----------
def _sin_modelo(granularidad: str | None = None) -> ErrorNegocio:
    return ErrorNegocio(404, "No hay un modelo activo." if granularidad is None else f"No hay un modelo activo para la granularidad {granularidad}.")


def _validar_pasos(granularidad: str, pasos: int) -> None:
    if pasos > MAX_PASOS[granularidad]:
        raise ErrorNegocio(422, f"pasos: como máximo {MAX_PASOS[granularidad]} en la granularidad {granularidad}.")


def _fecha_con_predicciones(db: Session, granularidad: str, fecha: date | None, pasos: int = 1) -> tuple[date, dict[str, Any]]:
    """La fecha pedida (o la más reciente) y los datos del modelo activo para esos `pasos`; 404 si no hay modelo, o no hay predicciones ese día."""
    _validar_pasos(granularidad, pasos)
    horizonte = granularidad.upper()  # en la base: DIA y SEMANA
    modelo = db.execute(text("SELECT min(fecha_objetivo) AS desde, max(fecha_objetivo) AS hasta, min(modelo) AS modelo, min(version_modelo) AS version "
                             "FROM v_ranking_activo WHERE horizonte = :h AND pasos = :p"), {"h": horizonte, "p": pasos}).mappings().one()
    if modelo["hasta"] is None:
        if db.execute(text("SELECT 1 FROM v_ranking_activo WHERE horizonte = :h LIMIT 1"), {"h": horizonte}).first() is None:
            raise _sin_modelo(granularidad)
        raise ErrorNegocio(404, f"No hay predicciones del modelo activo para {pasos} paso(s) en la granularidad {granularidad}.")
    if fecha is None:
        return modelo["hasta"], dict(modelo)
    if db.execute(text("SELECT 1 FROM v_ranking_activo WHERE horizonte = :h AND pasos = :p AND fecha_objetivo = :f LIMIT 1"),
                  {"h": horizonte, "p": pasos, "f": fecha}).first() is None:
        raise ErrorNegocio(404, f"No hay predicciones para {fecha} en la granularidad {granularidad} a {pasos} paso(s); hay del {modelo['desde']} al {modelo['hasta']}.")
    return fecha, dict(modelo)


# ---------- riesgo ----------
@router.get("/riesgo/ranking", response_model=RankingSalida, tags=["Riesgo"], summary="Ranking de colonias del modelo activo",
            description=("Colonias ordenadas de mayor a menor índice de riesgo según el modelo activo, con nivel (BAJO, MODERADO, ALTO, MUY_ALTO) y posición. `top_k` limita cuántas se devuelven." + ' `pasos` es el horizonte (1 a 70 en día, 1 a 10 en semana); `fecha_objetivo` por defecto es la más reciente con predicciones. Es una prioridad relativa (0-100), no una probabilidad; hay subregistro. Roles: MANDO, ANALISTA y ADMIN_DATOS.'),
            responses=respuestas(401, 404, 422, r404="No hay modelo activo o no hay predicciones para esa fecha y horizonte.", r422="Parámetros inválidos o `pasos` mayor al máximo de la granularidad."))
def ranking(db: Sesion, granularidad: GranularidadParam = "dia", fecha_objetivo: FechaParam = None, pasos: PasosParam = 1,
            top_k: Annotated[int, Query(ge=1, le=1000, description="Cuántas colonias, de mayor a menor riesgo")] = 20) -> RankingSalida:
    fecha, modelo = _fecha_con_predicciones(db, granularidad, fecha_objetivo, pasos)
    horizonte = granularidad.upper()
    filas = db.execute(text("SELECT id_colonia, colonia, score_riesgo::float AS score_riesgo, nivel_prioridad, posicion_ranking, en_top_k FROM v_ranking_activo "
                            "WHERE horizonte = :h AND pasos = :p AND fecha_objetivo = :f ORDER BY posicion_ranking LIMIT :k"),
                       {"h": horizonte, "p": pasos, "f": fecha, "k": top_k}).mappings().all()
    total = db.execute(text("SELECT count(*) FROM v_ranking_activo WHERE horizonte = :h AND pasos = :p AND fecha_objetivo = :f"),
                       {"h": horizonte, "p": pasos, "f": fecha}).scalar_one()
    return RankingSalida(granularidad=granularidad, pasos=pasos, fecha_objetivo=fecha, modelo=modelo["modelo"], version=modelo["version"], total=total,
                         colonias=[ColoniaRiesgo(**f) for f in filas])


@router.get("/riesgo/resumen", response_model=ResumenSalida, tags=["Riesgo"], summary="Resumen del ranking del periodo",
            description=("Agregados del periodo predicho: promedio del índice, cambio contra el periodo anterior, conteo de colonias por nivel y las 5 de mayor riesgo." + ' `pasos` es el horizonte (1 a 70 en día, 1 a 10 en semana); `fecha_objetivo` por defecto es la más reciente con predicciones. Es una prioridad relativa (0-100), no una probabilidad; hay subregistro. Roles: MANDO, ANALISTA y ADMIN_DATOS.'),
            responses=respuestas(401, 404, 422, r404="No hay modelo activo o no hay predicciones para esa fecha y horizonte.", r422="Parámetros inválidos o `pasos` mayor al máximo de la granularidad."))
def resumen(db: Sesion, granularidad: GranularidadParam = "dia", fecha_objetivo: FechaParam = None, pasos: PasosParam = 1) -> ResumenSalida:
    fecha, modelo = _fecha_con_predicciones(db, granularidad, fecha_objetivo, pasos)
    donde = "horizonte = :h AND pasos = :p"
    args = {"h": granularidad.upper(), "p": pasos, "f": fecha}
    niveles = db.execute(text(f"SELECT nivel_prioridad, count(*) AS n, sum(score_riesgo)::float AS suma FROM v_ranking_activo WHERE {donde} AND fecha_objetivo = :f GROUP BY 1"),
                         args).mappings().all()
    total = sum(n["n"] for n in niveles)
    promedio = sum(n["suma"] for n in niveles) / total
    anterior = db.execute(text(f"SELECT avg(score_riesgo)::float FROM v_ranking_activo WHERE {donde} AND fecha_objetivo = "
                               f"(SELECT max(fecha_objetivo) FROM v_ranking_activo WHERE {donde} AND fecha_objetivo < :f)"), args).scalar()
    top = db.execute(text(f"SELECT id_colonia, colonia, score_riesgo::float AS score_riesgo, nivel_prioridad, posicion_ranking, en_top_k FROM v_ranking_activo "
                          f"WHERE {donde} AND fecha_objetivo = :f ORDER BY posicion_ranking LIMIT 5"), args).mappings().all()
    return ResumenSalida(granularidad=granularidad, pasos=pasos, fecha_objetivo=fecha, modelo=modelo["modelo"], version=modelo["version"], total=total,
                         promedio=round(promedio, 1), cambio_promedio=None if anterior is None else round(promedio - anterior, 1),
                         por_nivel={k: next((n["n"] for n in niveles if n["nivel_prioridad"] == k), 0) for k in ("BAJO", "MODERADO", "ALTO", "MUY_ALTO")},
                         top=[ColoniaRiesgo(**f) for f in top])


@router.get("/riesgo/mapa", response_model=MapaSalida, tags=["Riesgo"], summary="Mapa de puntos: una colonia, un punto",
            description=("Latitud, longitud, índice y nivel de cada colonia con coordenadas, para el mapa de puntos. Nunca por domicilio ni evento." + ' `pasos` es el horizonte (1 a 70 en día, 1 a 10 en semana); `fecha_objetivo` por defecto es la más reciente con predicciones. Es una prioridad relativa (0-100), no una probabilidad; hay subregistro. Roles: MANDO, ANALISTA y ADMIN_DATOS.'),
            responses=respuestas(401, 404, 422, r404="No hay modelo activo o no hay predicciones para esa fecha y horizonte.", r422="Parámetros inválidos o `pasos` mayor al máximo de la granularidad."))
def mapa(db: Sesion, granularidad: GranularidadParam = "dia", fecha_objetivo: FechaParam = None, pasos: PasosParam = 1) -> MapaSalida:
    fecha, modelo = _fecha_con_predicciones(db, granularidad, fecha_objetivo, pasos)
    horizonte = granularidad.upper()
    filas = db.execute(text("SELECT id_colonia, colonia, latitud, longitud, score_riesgo::float AS score_riesgo, nivel_prioridad FROM v_ranking_activo "
                            "WHERE horizonte = :h AND pasos = :p AND fecha_objetivo = :f AND latitud IS NOT NULL AND longitud IS NOT NULL ORDER BY posicion_ranking"),
                       {"h": horizonte, "p": pasos, "f": fecha}).mappings().all()  # las colonias sin coordenadas no tienen punto
    return MapaSalida(granularidad=granularidad, pasos=pasos, fecha_objetivo=fecha, modelo=modelo["modelo"], version=modelo["version"], puntos=[PuntoMapa(**f) for f in filas])


@router.get("/riesgo/colonias/{id_colonia}", response_model=ColoniaRiesgoDetalle, tags=["Riesgo"], summary="Riesgo de una colonia",
            description=("Índice, nivel, posición, tendencia contra la predicción anterior y variables influyentes de una colonia." + ' `pasos` es el horizonte (1 a 70 en día, 1 a 10 en semana); `fecha_objetivo` por defecto es la más reciente con predicciones. Es una prioridad relativa (0-100), no una probabilidad; hay subregistro. Roles: MANDO, ANALISTA y ADMIN_DATOS.'),
            responses=respuestas(401, 404, 422, r404="No existe la colonia, no hay modelo activo o no hay predicción para esa colonia y fecha.", r422="Parámetros inválidos o `pasos` mayor al máximo de la granularidad."))
def riesgo_colonia(id_colonia: int, db: Sesion, granularidad: GranularidadParam = "dia", fecha_objetivo: FechaParam = None,
                   pasos: PasosParam = 1) -> ColoniaRiesgoDetalle:
    if db.execute(text("SELECT 1 FROM colonia WHERE id_colonia = :i"), {"i": id_colonia}).first() is None:
        raise ErrorNegocio(404, f"No existe la colonia {id_colonia}.")
    fecha, modelo = _fecha_con_predicciones(db, granularidad, fecha_objetivo, pasos)
    horizonte = granularidad.upper()
    fila = db.execute(text("SELECT id_colonia, colonia, score_riesgo::float AS score_riesgo, nivel_prioridad, posicion_ranking, en_top_k, variables_influyentes, "
                           "(SELECT count(*) FROM v_ranking_activo WHERE horizonte = :h AND pasos = :p AND fecha_objetivo = :f) AS total_colonias "
                           "FROM v_ranking_activo WHERE horizonte = :h AND pasos = :p AND fecha_objetivo = :f AND id_colonia = :i"),
                      {"h": horizonte, "p": pasos, "f": fecha, "i": id_colonia}).mappings().first()
    if fila is None:
        raise ErrorNegocio(404, f"No hay predicción para la colonia {id_colonia} el {fecha} (granularidad {granularidad}, {pasos} paso(s)).")
    anterior = db.execute(text("SELECT score_riesgo::float FROM v_ranking_activo WHERE horizonte = :h AND pasos = :p AND id_colonia = :i AND fecha_objetivo < :f "
                               "ORDER BY fecha_objetivo DESC LIMIT 1"), {"h": horizonte, "p": pasos, "i": id_colonia, "f": fecha}).scalar()
    cambio = None if anterior is None else round(fila["score_riesgo"] - anterior)
    variables = fila["variables_influyentes"]
    return ColoniaRiesgoDetalle(
        **{k: fila[k] for k in ("id_colonia", "colonia", "score_riesgo", "nivel_prioridad", "posicion_ranking", "en_top_k", "total_colonias")},
        granularidad=granularidad, pasos=pasos, fecha_objetivo=fecha, cambio_indice=cambio,
        tendencia=None if cambio is None else "SUBE" if cambio > 0 else "BAJA" if cambio < 0 else "IGUAL",
        variables_influyentes=[VariableInfluyente(**v) for v in variables] if variables else None, modelo=modelo["modelo"], version=modelo["version"])


# ---------- series históricas reales ----------
def _inicio_de_periodo(f: date, granularidad: str) -> date:
    return f if granularidad == "dia" else f - timedelta(days=f.weekday()) if granularidad == "semana" else f.replace(day=1)


def _siguiente(f: date, granularidad: str) -> date:
    return f + timedelta(days=1 if granularidad == "dia" else 7) if granularidad != "mes" else (f.replace(day=28) + timedelta(days=4)).replace(day=1)


@router.get("/incidencia/series", response_model=SerieSalida, tags=["Incidencia"], summary="Serie histórica de accidentes por periodo",
            description="Conteo de accidentes vigentes (nunca eliminados) por día, semana o mes, de la ciudad o de una colonia, opcionalmente de un tipo de robo. Es histórico, no estimado. Roles: MANDO, ANALISTA y ADMIN_DATOS.",
            responses=respuestas(401, 404, 422, r404="No existe la colonia.", r422="Tipo de robo desconocido, `desde` posterior a `hasta` o demasiados periodos en el rango."))
def series(db: Sesion, id_colonia: int | None = None, tipo_robo: Annotated[str | None, Query(description="Clave del tipo, p. ej. CASA_HABITACION")] = None,
           desde: date | None = None, hasta: date | None = None, granularidad: GranularidadSerie = "mes") -> SerieSalida:
    """Solo accidentes vigentes (nunca eliminados), agregados por periodo. Sin `id_colonia` es el total de la ciudad (incluye
    los que no tienen colonia). Los periodos sin accidentes salen con 0. Por defecto, los últimos 12 meses de datos."""
    if id_colonia is not None and db.execute(text("SELECT 1 FROM colonia WHERE id_colonia = :i"), {"i": id_colonia}).first() is None:
        raise ErrorNegocio(404, f"No existe la colonia {id_colonia}.")
    id_tipo = None
    if tipo_robo is not None:
        id_tipo = db.execute(text("SELECT id_tipo_robo FROM tipo_robo WHERE clave = :c"), {"c": tipo_robo}).scalar()
        if id_tipo is None:
            raise ErrorNegocio(422, f"Tipo de robo desconocido: {tipo_robo}.")
    hasta = hasta or db.execute(text("SELECT max(fecha_hecho) FROM v_accidentes_activos")).scalar() or date.today()
    desde = desde or (hasta - timedelta(days=365))
    if desde > hasta:
        raise ErrorNegocio(422, "«desde» no puede ser posterior a «hasta».")
    clave = {"dia": "fecha_hecho", "semana": "date_trunc('week', fecha_hecho)::date", "mes": "date_trunc('month', fecha_hecho)::date"}[granularidad]
    filas = db.execute(text(f"SELECT {clave} AS periodo, count(*) AS conteo FROM v_accidentes_activos WHERE fecha_hecho BETWEEN :d AND :h "
                            "AND (CAST(:c AS int) IS NULL OR id_colonia = :c) AND (CAST(:t AS int) IS NULL OR id_tipo_robo = :t) GROUP BY 1"),
                       {"d": desde, "h": hasta, "c": id_colonia, "t": id_tipo}).all()
    conteos, periodo, serie = dict(filas), _inicio_de_periodo(desde, granularidad), []
    while periodo <= hasta:
        if len(serie) >= MAX_PUNTOS_SERIE:
            raise ErrorNegocio(422, f"El rango tiene demasiados periodos; pida a lo más {MAX_PUNTOS_SERIE} o use una granularidad más gruesa.")
        serie.append(PuntoSerie(periodo=periodo.strftime("%Y-%m" if granularidad == "mes" else "%Y-%m-%d"), conteo=conteos.get(periodo, 0)))
        periodo = _siguiente(periodo, granularidad)
    return SerieSalida(granularidad=granularidad, id_colonia=id_colonia, tipo_robo=tipo_robo, desde=desde, hasta=hasta, serie=serie)


@router.get("/incidencia/resumen", response_model=ResumenIncidenciaSalida, tags=["Incidencia"],
            summary="Resumen histórico de los últimos días con datos",
            description="Ventana de `dias` días (1 a 365) que termina en `hasta` o en el último dato cargado: total, desglose por tipo, por día de la semana y las 5 colonias con más robos; con `id_colonia` agrega comparación con la ventana previa y posición. Solo agregados vigentes, sin calle. Roles: MANDO, ANALISTA y ADMIN_DATOS.",
            responses=respuestas(401, 404, 422, r404="No existe la colonia o no hay accidentes cargados."))
def resumen_incidencia(db: Sesion, id_colonia: int | None = None, dias: Annotated[int, Query(ge=1, le=365)] = 30,
                       hasta: Annotated[date | None, Query(description="Fin de la ventana; por defecto, el último dato cargado")] = None) -> ResumenIncidenciaSalida:
    """Ventana de `dias` días que termina en `hasta` (el front manda el corte de datos del modelo activo) o, sin él, en el último dato cargado (no en hoy). Solo accidentes vigentes y agregados.
    Con `id_colonia` no hay top y se agregan `anterior` (los `dias` previos) y `posicion` entre las colonias activas."""
    if id_colonia is not None and db.execute(text("SELECT 1 FROM colonia WHERE id_colonia = :i"), {"i": id_colonia}).first() is None:
        raise ErrorNegocio(404, f"No existe la colonia {id_colonia}.")
    hasta = hasta or db.execute(text("SELECT max(fecha_hecho) FROM v_accidentes_activos")).scalar()
    if hasta is None:
        raise ErrorNegocio(404, "No hay accidentes cargados.")
    desde = hasta - timedelta(days=dias - 1)
    p = {"d": desde, "h": hasta, "c": id_colonia}
    filtro = "fecha_hecho BETWEEN :d AND :h AND (CAST(:c AS int) IS NULL OR id_colonia = :c)"
    por_tipo = db.execute(text("SELECT t.clave, t.nombre, count(a.id_robo) AS conteo FROM tipo_robo t LEFT JOIN v_accidentes_activos a "
                               "ON a.id_tipo_robo = t.id_tipo_robo AND a.fecha_hecho BETWEEN :d AND :h AND (CAST(:c AS int) IS NULL OR a.id_colonia = :c) "
                               "WHERE t.activo GROUP BY t.id_tipo_robo, t.clave, t.nombre ORDER BY conteo DESC, t.nombre"), p).all()
    por_dia = dict(db.execute(text(f"SELECT extract(isodow FROM fecha_hecho)::int, count(*) FROM v_accidentes_activos WHERE {filtro} GROUP BY 1"), p).all())
    top = []
    if id_colonia is None:
        top = db.execute(text("SELECT id_colonia, colonia, count(*) AS conteo FROM v_accidentes_activos WHERE fecha_hecho BETWEEN :d AND :h "
                              "AND id_colonia IS NOT NULL GROUP BY id_colonia, colonia ORDER BY conteo DESC, colonia LIMIT 5"), p).all()
    anterior = posicion = total_colonias = None
    if id_colonia is not None:
        anterior = db.execute(text("SELECT count(*) FROM v_accidentes_activos WHERE id_colonia = :c AND fecha_hecho BETWEEN :d AND :h"),
                              {"c": id_colonia, "d": desde - timedelta(days=dias), "h": desde - timedelta(days=1)}).scalar()
        posicion, total_colonias = db.execute(text(
            "WITH n AS (SELECT c.id_colonia, count(a.id_robo) AS k FROM colonia c LEFT JOIN v_accidentes_activos a "
            "ON a.id_colonia = c.id_colonia AND a.fecha_hecho BETWEEN :d AND :h WHERE c.activa GROUP BY c.id_colonia) "
            "SELECT 1 + count(*) FILTER (WHERE k > (SELECT k FROM n WHERE id_colonia = :c)), count(*) FROM n"), p).one()
    return ResumenIncidenciaSalida(
        desde=desde, hasta=hasta, dias=dias, id_colonia=id_colonia, total=sum(r.conteo for r in por_tipo),
        por_tipo=[ConteoTipo(clave=r.clave, nombre=r.nombre, conteo=r.conteo) for r in por_tipo],
        por_dia_semana=[ConteoDia(dia=i, conteo=por_dia.get(i, 0)) for i in range(1, 8)],
        top_colonias=[ConteoColonia(id_colonia=r.id_colonia, colonia=r.colonia, conteo=r.conteo) for r in top],
        anterior=anterior, posicion=posicion, total_colonias=total_colonias)


# ---------- modelo activo ----------
def _resumen_de_metricas(metricas: dict | None) -> dict | None:
    """Las métricas guardadas sin las tablas por mes y por trimestre (pesadas y de detalle)."""
    if not metricas:
        return None
    resultados = {n: {k: v for k, v in r.items() if k not in ("por_mes", "por_trimestre")} for n, r in metricas.get("resultados", {}).items()}
    return {**{k: v for k, v in metricas.items() if k != "resultados"}, "resultados": resultados}


@router.get("/modelos/activo", response_model=ModelosActivosSalida, tags=["Modelos"], summary="Modelos activos",
            description="Un modelo activo por granularidad y grupo de horizonte: nombre, versión, fecha de entrenamiento, fecha de corte de los datos, rango de fechas con predicciones, métricas y advertencias. `datos_modificados_desde_entrenamiento` avisa si los datos cambiaron después de entrenar. Roles: MANDO, ANALISTA y ADMIN_DATOS.",
            responses=respuestas(401, 404, r404="No hay un modelo activo."))
def modelos_activos(db: Sesion) -> ModelosActivosSalida:
    """Los modelos activos (uno por granularidad y grupo de horizonte), cada uno con su propia fecha de entrenamiento y su propia bandera de datos modificados."""
    versiones = db.execute(text("SELECT id_version_modelo, granularidad, nombre_algoritmo, version, entrenado_en, fecha_corte_datos, metricas_validacion, metricas_prueba, "
                                "coalesce(horizonte_min, 1) AS pasos_desde, coalesce(horizonte_max, 1) AS pasos_hasta "
                                "FROM version_modelo WHERE es_activa ORDER BY granularidad, pasos_desde")).mappings().all()
    if not versiones:
        raise _sin_modelo()
    salida = []
    for v in versiones:
        rango = db.execute(text("SELECT min(fecha_objetivo) AS desde, max(fecha_objetivo) AS hasta FROM v_ranking_activo WHERE horizonte = :h AND version_modelo = :v"),
                           {"h": v["granularidad"], "v": v["version"]}).mappings().one()
        if rango["desde"] is None:  # activa pero sin predicciones: no hay nada que mostrar
            raise _sin_modelo(v["granularidad"].lower())
        modificados = db.execute(text("SELECT EXISTS (SELECT 1 FROM historial_robo WHERE ocurrido_en > :e) OR EXISTS (SELECT 1 FROM lote_carga WHERE cargado_en > :e)"),
                                 {"e": v["entrenado_en"]}).scalar_one()  # alta, modificación, eliminación, restauración o carga de lote posteriores
        salida.append(ModeloActivoSalida(
            granularidad=v["granularidad"].lower(), pasos_desde=v["pasos_desde"], pasos_hasta=v["pasos_hasta"], modelo=v["nombre_algoritmo"], version=v["version"], entrenado_en=v["entrenado_en"], fecha_corte_datos=v["fecha_corte_datos"],
            datos_modificados_desde_entrenamiento=modificados, predicciones=RangoFechas(desde=rango["desde"], hasta=rango["hasta"]),
            metricas_validacion=_resumen_de_metricas(v["metricas_validacion"]), metricas_prueba=_resumen_de_metricas(v["metricas_prueba"]), advertencias=ADVERTENCIAS))
    return ModelosActivosSalida(modelos=salida)
