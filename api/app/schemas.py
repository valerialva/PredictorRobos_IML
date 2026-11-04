"""Esquemas Pydantic: entrada (extra="forbid", RN3) y salida separadas. Nombres como en la BD."""
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Any, ClassVar, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

T = TypeVar("T")
FormaAccion = Literal["CON_VIOLENCIA", "SIN_VIOLENCIA"]
Origen = Literal["FISCALIA", "CSV", "ENCUESTA"]
EstadoColonia = Literal["VALIDADA", "AMBIGUA", "SIN_COLONIA"]
Horizonte = Literal["DIA", "SEMANA", "MES"]
NivelPrioridad = Literal["BAJO", "MODERADO", "ALTO", "MUY_ALTO"]
Latitud = Annotated[float, Field(ge=20.80, le=21.40)]  # caja aproximada de León (ck_colonia_*)
Longitud = Annotated[float, Field(ge=-102.00, le=-101.35)]


class Entrada(BaseModel):
    """Rechaza cualquier campo no declarado (calle, datos personales, origen...)."""
    model_config = ConfigDict(extra="forbid")


class EntradaParcial(Entrada):
    """PATCH: al menos un campo, y los no nulables no admiten null explícito."""
    NO_NULOS: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def _revisar(self) -> "EntradaParcial":
        if not self.model_fields_set:
            raise ValueError("Indique al menos un campo a modificar.")
        for campo in self.model_fields_set & self.NO_NULOS:
            if getattr(self, campo) is None:
                raise ValueError(f"{campo} no admite null.")
        return self


class Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Pagina(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


# ---------- Colonias ----------
class ColoniaCrear(Entrada):
    model_config = ConfigDict(json_schema_extra={"examples": [{"nombre_oficial": "Los Paraísos", "latitud": 21.1236, "longitud": -101.6826, "clave_cartografica": "LP-0001", "cartografia_validada": False}]})
    nombre_oficial: str = Field(min_length=1, max_length=150)
    latitud: Latitud | None = None
    longitud: Longitud | None = None
    clave_cartografica: str | None = Field(default=None, max_length=30)
    cartografia_validada: bool = False

    @model_validator(mode="after")
    def _lat_lon_juntas(self) -> "ColoniaCrear":
        if (self.latitud is None) != (self.longitud is None):
            raise ValueError("latitud y longitud deben venir juntas o ninguna.")
        return self


class ColoniaActualizar(EntradaParcial):
    model_config = ConfigDict(json_schema_extra={"examples": [{"cartografia_validada": True}]})
    NO_NULOS = frozenset({"nombre_oficial", "cartografia_validada", "activa"})
    nombre_oficial: str | None = Field(default=None, min_length=1, max_length=150)
    latitud: Latitud | None = None
    longitud: Longitud | None = None
    clave_cartografica: str | None = Field(default=None, max_length=30)
    cartografia_validada: bool | None = None
    activa: bool | None = None


class ColoniaSalida(Salida):
    model_config = ConfigDict(json_schema_extra={"examples": [{"id_colonia": 12, "nombre_oficial": "Los Paraísos", "nombre_normalizado": "los paraisos", "latitud": 21.1236, "longitud": -101.6826, "clave_cartografica": "LP-0001", "cartografia_validada": False, "activa": True}]})
    id_colonia: int
    nombre_oficial: str
    nombre_normalizado: str
    latitud: float | None
    longitud: float | None
    clave_cartografica: str | None
    cartografia_validada: bool
    activa: bool


class TipoRoboSalida(Salida):
    model_config = ConfigDict(json_schema_extra={"examples": [{"id_tipo_robo": 1, "clave": "CASA_HABITACION", "nombre": "Casa habitación"}]})
    id_tipo_robo: int
    clave: str
    nombre: str


# ---------- Accidentes (robo_reportado) ----------
# León está en hora central de México, UTC-6 todo el año: el país abolió el horario de verano en 2022.
# Fijo con timedelta (sin tzdata ni zoneinfo, que no vienen en la imagen); si volviera el horario de verano, cambiar a zoneinfo.
ZONA_MX = timezone(timedelta(hours=-6))


def hoy_mx(ahora: datetime | None = None) -> date:
    """Fecha de hoy en México; `ahora` (con zona) permite fijar el reloj en las pruebas."""
    return (ahora or datetime.now(timezone.utc)).astimezone(ZONA_MX).date()


def fecha_valida_en(valor: date | None, ahora: datetime | None = None) -> date | None:
    if valor is None:
        return valor
    if valor > hoy_mx(ahora):  # R10: con date.today() (UTC) entre las 18:00 y las 24:00 locales ya era «mañana»
        raise ValueError("no puede ser una fecha futura.")
    if valor < date(2020, 1, 1):
        raise ValueError("no puede ser anterior a 2020-01-01.")
    return valor


def _fecha_valida(valor: date | None) -> date | None:  # pydantic trata un 2.º parámetro como `info`: se envuelve sin él
    return fecha_valida_en(valor)


class AccidenteCrear(Entrada):
    model_config = ConfigDict(json_schema_extra={"examples": [{"fecha_hecho": "2026-08-15", "id_tipo_robo": 1, "id_colonia": 12, "forma_accion": "SIN_VIOLENCIA", "requiere_verificacion": False}]})
    fecha_hecho: date
    id_tipo_robo: int
    id_colonia: int
    forma_accion: FormaAccion
    requiere_verificacion: bool = False  # SC-001: marca informativa

    _fecha = field_validator("fecha_hecho")(_fecha_valida)


class AccidenteActualizar(EntradaParcial):
    model_config = ConfigDict(json_schema_extra={"examples": [{"forma_accion": "CON_VIOLENCIA", "requiere_verificacion": True}]})
    NO_NULOS = frozenset({"fecha_hecho", "id_tipo_robo", "id_colonia", "forma_accion", "requiere_verificacion"})
    fecha_hecho: date | None = None
    id_tipo_robo: int | None = None
    id_colonia: int | None = None
    forma_accion: FormaAccion | None = None
    requiere_verificacion: bool | None = None

    _fecha = field_validator("fecha_hecho")(_fecha_valida)


class AccidenteSalida(Salida):
    model_config = ConfigDict(json_schema_extra={"examples": [{"id_robo": 5001, "fecha_hecho": "2026-08-15", "id_tipo_robo": 1, "tipo_robo": "Casa habitación", "id_colonia": 12, "colonia": "Los Paraísos", "forma_accion": "SIN_VIOLENCIA", "estado_colonia": "VALIDADA", "origen": "ENCUESTA", "eliminado": False, "requiere_verificacion": False, "creado_en": "2026-08-16T15:30:00Z", "actualizado_en": "2026-08-16T15:30:00Z"}]})
    id_robo: int
    fecha_hecho: date
    id_tipo_robo: int
    tipo_robo: str
    id_colonia: int | None
    colonia: str | None
    forma_accion: FormaAccion | None
    estado_colonia: EstadoColonia
    origen: Origen
    eliminado: bool
    requiere_verificacion: bool
    creado_en: datetime
    actualizado_en: datetime


class HistorialSalida(Salida):
    model_config = ConfigDict(json_schema_extra={"examples": [{"id_historial": 80, "id_robo": 5001, "id_usuario": 2, "accion": "MODIFICAR", "valores_anteriores": {"forma_accion": "SIN_VIOLENCIA"}, "valores_nuevos": {"forma_accion": "CON_VIOLENCIA"}, "motivo": None, "ocurrido_en": "2026-08-17T10:00:00Z"}]})
    id_historial: int
    id_robo: int
    id_usuario: int
    accion: Literal["CREAR", "MODIFICAR", "ELIMINAR", "RESTAURAR"]
    valores_anteriores: dict[str, Any] | None
    valores_nuevos: dict[str, Any] | None
    motivo: str | None
    ocurrido_en: datetime


# ---------- Riesgo del modelo activo (SC-005) ----------
GranularidadRiesgo = Literal["dia", "semana"]  # la base guarda DIA y SEMANA
TendenciaRiesgo = Literal["SUBE", "BAJA", "IGUAL"]
GranularidadSerie = Literal["dia", "semana", "mes"]


class VariableInfluyente(BaseModel):
    variable: str
    peso: float


class RangoFechas(BaseModel):
    desde: date
    hasta: date


class ColoniaRiesgo(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"id_colonia": 12, "colonia": "Los Paraísos", "score_riesgo": 72.4, "nivel_prioridad": "MUY_ALTO", "posicion_ranking": 1, "en_top_k": True}]})
    id_colonia: int
    colonia: str
    score_riesgo: float = Field(ge=0, le=100)  # índice 0-100: prioridad relativa entre colonias, no probabilidad
    nivel_prioridad: NivelPrioridad
    posicion_ranking: int = Field(ge=1)
    en_top_k: bool


class RankingSalida(BaseModel):
    granularidad: GranularidadRiesgo
    pasos: int = 1  # periodos entre el último dato y el periodo predicho
    fecha_objetivo: date
    modelo: str
    version: str
    total: int  # colonias con predicción ese día; `colonias` trae solo las `top_k` primeras
    colonias: list[ColoniaRiesgo]


class PuntoMapa(BaseModel):
    id_colonia: int
    colonia: str
    latitud: float
    longitud: float
    score_riesgo: float = Field(ge=0, le=100)
    nivel_prioridad: NivelPrioridad


class MapaSalida(BaseModel):
    granularidad: GranularidadRiesgo
    pasos: int = 1
    fecha_objetivo: date
    modelo: str
    version: str
    puntos: list[PuntoMapa]


class ResumenSalida(BaseModel):
    """Resumen del ranking de un periodo (SC-009): agregados por colonia, nunca por evento."""
    granularidad: GranularidadRiesgo
    pasos: int = 1
    fecha_objetivo: date
    modelo: str
    version: str
    total: int  # colonias con predicción ese periodo
    promedio: float  # índice medio (0-100)
    cambio_promedio: float | None  # contra el periodo anterior con predicciones; None si no hay
    por_nivel: dict[NivelPrioridad, int]
    top: list[ColoniaRiesgo]  # las 5 de mayor riesgo


class ColoniaRiesgoDetalle(ColoniaRiesgo):
    granularidad: GranularidadRiesgo
    pasos: int = 1
    fecha_objetivo: date
    total_colonias: int
    cambio_indice: int | None  # contra la predicción anterior de la colonia; None si no hay anterior
    tendencia: TendenciaRiesgo | None
    variables_influyentes: list[VariableInfluyente] | None
    modelo: str
    version: str


class PuntoSerie(BaseModel):
    periodo: str  # día y semana: YYYY-MM-DD (en semana, el lunes); mes: YYYY-MM
    conteo: int


class SerieSalida(BaseModel):
    granularidad: GranularidadSerie
    id_colonia: int | None
    tipo_robo: str | None
    desde: date
    hasta: date
    serie: list[PuntoSerie]


class ConteoTipo(BaseModel):
    clave: str
    nombre: str
    conteo: int


class ConteoDia(BaseModel):
    dia: int  # 1 = lunes ... 7 = domingo (ISO)
    conteo: int


class ConteoColonia(BaseModel):
    id_colonia: int
    colonia: str
    conteo: int


class ResumenIncidenciaSalida(BaseModel):
    """Histórico agregado de los últimos `dias` días con datos (SC-011): nunca registros individuales ni calle."""
    desde: date
    hasta: date
    dias: int
    id_colonia: int | None
    total: int
    por_tipo: list[ConteoTipo]
    por_dia_semana: list[ConteoDia]  # siempre 7, de lunes a domingo
    top_colonias: list[ConteoColonia]  # las 5 con más robos; vacío si se pidió una colonia
    anterior: int | None = None  # solo con id_colonia: robos de los `dias` días previos
    posicion: int | None = None  # solo con id_colonia: lugar entre las colonias activas por robos (1 = la que más)
    total_colonias: int | None = None


class ModeloActivoSalida(BaseModel):
    granularidad: GranularidadRiesgo
    pasos_desde: int = 1  # grupo de horizonte del modelo (un modelo directo por grupo, D25)
    pasos_hasta: int = 1
    modelo: str
    version: str
    entrenado_en: datetime
    fecha_corte_datos: date | None
    datos_modificados_desde_entrenamiento: bool
    predicciones: RangoFechas  # fechas con predicciones: el selector de fecha solo ofrece este rango
    metricas_validacion: dict[str, Any] | None
    metricas_prueba: dict[str, Any] | None
    advertencias: list[str]


class ModelosActivosSalida(BaseModel):
    modelos: list[ModeloActivoSalida]


class RechazoCsv(BaseModel):
    fila: int  # número de fila de datos (1 = la primera después del encabezado)
    motivo: str


class ImportacionSalida(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"id_lote": 9, "nombre_archivo": "robos_septiembre.csv", "leidas": 120, "insertadas": 118, "rechazadas": 2, "rechazos": [{"fila": 14, "motivo": "fecha_hecho: no puede ser una fecha futura."}], "rechazos_omitidos": 0, "columnas_ignoradas": ["calle"]}]})
    id_lote: int
    nombre_archivo: str
    leidas: int
    insertadas: int
    rechazadas: int
    rechazos: list[RechazoCsv]  # los primeros; `rechazos_omitidos` cuenta el resto
    rechazos_omitidos: int
    columnas_ignoradas: list[str]  # columnas que no se leen (p. ej. calle: nunca se guarda)


class LoteSalida(BaseModel):
    id_lote: int
    tipo_carga: str
    nombre_archivo: str
    fecha_corte: date | None
    registros_leidos: int
    registros_validos: int
    registros_excluidos: int
    estado: str
    cargado_en: datetime
    correo: str


class LotesSalida(BaseModel):
    lotes: list[LoteSalida]


class ActivarEntrada(Entrada):
    """Activar el juego de versiones de una corrida de `predecir` (SC-008 L7): ADMIN_DATOS, con motivo."""
    model_config = ConfigDict(json_schema_extra={"examples": [{"id_corrida": 7, "motivo": "Mejor resultado en la prueba que el baseline vigente"}]})
    id_corrida: int = Field(gt=0)
    motivo: str = Field(min_length=10, max_length=500, description="Por qué se activa (mínimo 10 caracteres)")

    @field_validator("motivo")
    @classmethod
    def _motivo_con_texto(cls, v: str) -> str:
        if len(v.strip()) < 10:
            raise ValueError("el motivo debe tener al menos 10 caracteres.")
        return v.strip()


class VersionJuego(BaseModel):
    id_version_modelo: int
    granularidad: GranularidadRiesgo
    modelo: str
    version: str
    horizonte_min: int | None
    horizonte_max: int | None
    entrenado_en: datetime
    fecha_corte_datos: date | None
    es_activa: bool
    metricas_prueba: dict[str, Any] | None


class JuegoSalida(BaseModel):
    id_corrida: int
    corrida_en: datetime
    corte: date | None
    activo: bool  # todas sus versiones están activas
    versiones_faltantes: list[int]
    versiones: list[VersionJuego]


class JuegosSalida(BaseModel):
    juegos: list[JuegoSalida]


class ActivacionSalida(BaseModel):
    id_activacion: int
    id_corrida: int
    activada_en: datetime
    correo: str
    motivo: str
    versiones_activadas: list[dict[str, Any]]
    versiones_previas: list[dict[str, Any]]


class ActivacionesSalida(BaseModel):
    activaciones: list[ActivacionSalida]


class LoginEntrada(Entrada):
    model_config = ConfigDict(json_schema_extra={"examples": [{"correo": "analista@ejemplo.mx", "password": "su-contraseña"}]})
    correo: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class CambiarPasswordEntrada(Entrada):
    model_config = ConfigDict(json_schema_extra={"examples": [{"password_actual": "contraseña-actual", "password_nueva": "contraseña-nueva-123"}]})
    password_actual: str = Field(min_length=1, max_length=128)
    password_nueva: str = Field(min_length=8, max_length=128)


class UsuarioSalida(Salida):
    model_config = ConfigDict(json_schema_extra={"examples": [{"id_usuario": 2, "correo": "analista@ejemplo.mx", "nombre_completo": "Analista de Ejemplo", "rol": "ANALISTA"}]})
    id_usuario: int
    correo: str
    nombre_completo: str
    rol: str


class TokenSalida(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...", "token_type": "bearer", "expires_in": 1800, "usuario": {"id_usuario": 2, "correo": "analista@ejemplo.mx", "nombre_completo": "Analista de Ejemplo", "rol": "ANALISTA"}}]})
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int  # segundos
    usuario: UsuarioSalida
