"""Modelos del DER (A3). Nombres, tipos, PK, FK y UQ iguales a docs/diagramas.pdf."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Date, DateTime, Double, ForeignKey,
    Identity, Index, Integer, SmallInteger, String, UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import CHAR, INET, JSONB
from sqlalchemy.types import Numeric
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

_ahora = func.now()


def _en(columna: str, valores: tuple[str, ...]) -> str:
    return f"{columna} IN ({', '.join(repr(v) for v in valores)})"


# ---------- Seguridad y auditoría ----------
class Rol(Base):
    __tablename__ = "rol"
    __table_args__ = (CheckConstraint(_en("nombre", ("ANALISTA", "MANDO", "ADMIN_DATOS")), name="ck_rol_nombre"),)

    id_rol: Mapped[int] = mapped_column(SmallInteger, Identity(always=True), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(30), unique=True)
    descripcion: Mapped[str | None] = mapped_column(String(200))


class Usuario(Base):
    __tablename__ = "usuario"

    id_usuario: Mapped[int] = mapped_column(Integer, Identity(always=True), primary_key=True)
    id_rol: Mapped[int] = mapped_column(ForeignKey("rol.id_rol"))
    correo: Mapped[str] = mapped_column(String(254), unique=True)
    nombre_completo: Mapped[str] = mapped_column(String(120))
    hash_password: Mapped[str] = mapped_column(String(255))
    activo: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_ahora)


class BitacoraAuditoria(Base):
    __tablename__ = "bitacora_auditoria"
    __table_args__ = (
        CheckConstraint(_en("metodo_http", ("GET", "POST", "PUT", "PATCH", "DELETE")), name="ck_bitacora_metodo_http"),
        CheckConstraint("codigo_respuesta BETWEEN 100 AND 599", name="ck_bitacora_codigo_respuesta"),
    )

    id_bitacora: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    id_usuario: Mapped[int | None] = mapped_column(ForeignKey("usuario.id_usuario"))  # NULL: login fallido
    accion: Mapped[str] = mapped_column(String(60))
    endpoint: Mapped[str] = mapped_column(String(200))
    metodo_http: Mapped[str] = mapped_column(String(7))
    codigo_respuesta: Mapped[int] = mapped_column(SmallInteger)
    ip_origen: Mapped[str | None] = mapped_column(INET)
    ocurrido_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_ahora)


# ---------- Territorio y catálogos ----------
class Colonia(Base):
    __tablename__ = "colonia"
    __table_args__ = (
        CheckConstraint("latitud BETWEEN 20.80 AND 21.40", name="ck_colonia_latitud"),  # caja aprox. de León
        CheckConstraint("longitud BETWEEN -102.00 AND -101.35", name="ck_colonia_longitud"),
        CheckConstraint("(latitud IS NULL) = (longitud IS NULL)", name="ck_colonia_lat_lon_juntas"),
    )

    id_colonia: Mapped[int] = mapped_column(Integer, Identity(always=True), primary_key=True)
    nombre_oficial: Mapped[str] = mapped_column(String(150))
    nombre_normalizado: Mapped[str] = mapped_column(String(150), unique=True)
    latitud: Mapped[float | None] = mapped_column(Double)
    longitud: Mapped[float | None] = mapped_column(Double)
    clave_cartografica: Mapped[str | None] = mapped_column(String(30), unique=True)
    cartografia_validada: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    activa: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class ColoniaAlias(Base):
    __tablename__ = "colonia_alias"
    __table_args__ = (CheckConstraint(_en("origen", ("FISCALIA", "MANUAL")), name="ck_colonia_alias_origen"),)

    id_alias: Mapped[int] = mapped_column(Integer, Identity(always=True), primary_key=True)
    id_colonia: Mapped[int] = mapped_column(ForeignKey("colonia.id_colonia", ondelete="CASCADE"))
    alias_normalizado: Mapped[str] = mapped_column(String(150), unique=True)
    origen: Mapped[str] = mapped_column(String(10))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_ahora)


class TipoRobo(Base):
    __tablename__ = "tipo_robo"

    id_tipo_robo: Mapped[int] = mapped_column(SmallInteger, Identity(always=True), primary_key=True)
    clave: Mapped[str] = mapped_column(String(30), unique=True)
    nombre: Mapped[str] = mapped_column(String(80))
    activo: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


# ---------- Carga y datos históricos ----------
class LoteCarga(Base):
    __tablename__ = "lote_carga"
    __table_args__ = (
        CheckConstraint(_en("tipo_carga", ("FISCALIA", "CSV")), name="ck_lote_carga_tipo_carga"),
        CheckConstraint(_en("estado", ("RECIBIDO", "PROCESANDO", "PROCESADO", "ERROR")), name="ck_lote_carga_estado"),
        CheckConstraint("registros_leidos >= 0", name="ck_lote_carga_leidos"),
        CheckConstraint("registros_validos >= 0", name="ck_lote_carga_validos"),
        CheckConstraint("registros_excluidos >= 0", name="ck_lote_carga_excluidos"),
        CheckConstraint("registros_validos + registros_excluidos <= registros_leidos", name="ck_lote_carga_suma"),
    )

    id_lote: Mapped[int] = mapped_column(Integer, Identity(always=True), primary_key=True)
    id_usuario: Mapped[int] = mapped_column(ForeignKey("usuario.id_usuario"))
    tipo_carga: Mapped[str] = mapped_column(String(8))
    nombre_archivo: Mapped[str] = mapped_column(String(255))
    hash_archivo: Mapped[str] = mapped_column(CHAR(64), unique=True)
    version_dataset: Mapped[str | None] = mapped_column(String(30))
    fecha_corte: Mapped[date | None] = mapped_column(Date)
    registros_leidos: Mapped[int] = mapped_column(Integer)
    registros_validos: Mapped[int] = mapped_column(Integer)
    registros_excluidos: Mapped[int] = mapped_column(Integer)
    estado: Mapped[str] = mapped_column(String(10))
    cargado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_ahora)


class RoboReportado(Base):
    __tablename__ = "robo_reportado"
    __table_args__ = (
        UniqueConstraint("id_lote", "fila_origen", name="uq_robo_lote_fila"),
        CheckConstraint("fila_origen > 0", name="ck_robo_fila_origen"),
        CheckConstraint(_en("forma_accion", ("CON_VIOLENCIA", "SIN_VIOLENCIA")), name="ck_robo_forma_accion"),
        CheckConstraint(_en("estado_colonia", ("VALIDADA", "AMBIGUA", "SIN_COLONIA")), name="ck_robo_estado_colonia"),
        CheckConstraint(_en("origen", ("FISCALIA", "CSV", "ENCUESTA")), name="ck_robo_origen"),
        CheckConstraint("(estado_colonia = 'VALIDADA') = (id_colonia IS NOT NULL)", name="ck_robo_colonia_validada"),
        CheckConstraint("(origen = 'ENCUESTA') = (id_lote IS NULL)", name="ck_robo_encuesta_sin_lote"),
        CheckConstraint("(id_lote IS NULL) = (fila_origen IS NULL)", name="ck_robo_lote_fila"),
        CheckConstraint("origen = 'FISCALIA' OR forma_accion IS NOT NULL", name="ck_robo_forma_accion_requerida"),
        Index("ix_robo_listado", text("fecha_hecho DESC"), text("id_robo DESC"), postgresql_where=text("NOT eliminado")),
    )

    id_robo: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    id_lote: Mapped[int | None] = mapped_column(ForeignKey("lote_carga.id_lote"))
    id_tipo_robo: Mapped[int] = mapped_column(ForeignKey("tipo_robo.id_tipo_robo"))
    id_colonia: Mapped[int | None] = mapped_column(ForeignKey("colonia.id_colonia"))
    fecha_hecho: Mapped[date] = mapped_column(Date)
    fila_origen: Mapped[int | None] = mapped_column(Integer)
    forma_accion: Mapped[str | None] = mapped_column(String(13))
    estado_colonia: Mapped[str] = mapped_column(String(11))
    origen: Mapped[str] = mapped_column(String(8))
    eliminado: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    requiere_verificacion: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))  # SC-001
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_ahora)
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_ahora)


class HistorialRobo(Base):
    __tablename__ = "historial_robo"
    __table_args__ = (
        CheckConstraint(_en("accion", ("CREAR", "MODIFICAR", "ELIMINAR", "RESTAURAR")), name="ck_historial_accion"),
        CheckConstraint("accion <> 'ELIMINAR' OR motivo IS NOT NULL", name="ck_historial_eliminar_motivo"),
    )

    id_historial: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    id_robo: Mapped[int] = mapped_column(ForeignKey("robo_reportado.id_robo"))
    id_usuario: Mapped[int] = mapped_column(ForeignKey("usuario.id_usuario"))
    accion: Mapped[str] = mapped_column(String(10))
    valores_anteriores: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    valores_nuevos: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    motivo: Mapped[str | None] = mapped_column(String(200))
    ocurrido_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_ahora)


# ---------- Modelo y predicciones ----------
class VersionModelo(Base):
    __tablename__ = "version_modelo"
    __table_args__ = (
        UniqueConstraint("nombre_algoritmo", "version", name="uq_version_modelo_algoritmo_version"),
        CheckConstraint(
            _en("nombre_algoritmo", ("BASELINE_PROMEDIO", "REGRESION_LOGISTICA", "RANDOM_FOREST", "POISSON_GLM", "XGBOOST", "HIST_GRADIENT_BOOSTING")),
            name="ck_version_modelo_algoritmo",
        ),
        CheckConstraint("umbral_percentil BETWEEN 50 AND 99", name="ck_version_modelo_umbral"),
        CheckConstraint("periodo_eval_fin >= periodo_eval_inicio", name="ck_version_modelo_periodo"),
        CheckConstraint("k_evaluacion > 0", name="ck_version_modelo_k"),
        CheckConstraint("recall_at_k BETWEEN 0 AND 1", name="ck_version_modelo_recall"),
        CheckConstraint("precision_at_k BETWEEN 0 AND 1", name="ck_version_modelo_precision"),
        CheckConstraint("f1_score BETWEEN 0 AND 1", name="ck_version_modelo_f1"),
        CheckConstraint("pr_auc BETWEEN 0 AND 1", name="ck_version_modelo_pr_auc"),
        CheckConstraint(_en("granularidad", ("DIA", "SEMANA")), name="ck_version_modelo_granularidad"),
        Index("ux_version_modelo_activa", "granularidad", unique=True, postgresql_where=text("es_activa")),  # una activa por horizonte
        CheckConstraint("NOT es_activa OR granularidad IS NOT NULL", name="ck_version_modelo_activa_granularidad"),
    )

    id_version_modelo: Mapped[int] = mapped_column(Integer, Identity(always=True), primary_key=True)
    nombre_algoritmo: Mapped[str] = mapped_column(String(30))
    version: Mapped[str] = mapped_column(String(20))
    version_dataset: Mapped[str] = mapped_column(String(30))
    variables_usadas: Mapped[Any] = mapped_column(JSONB)
    hiperparametros: Mapped[Any] = mapped_column(JSONB)
    umbral_percentil: Mapped[Decimal] = mapped_column(Numeric(4, 1), server_default=text("80.0"))
    periodo_eval_inicio: Mapped[date] = mapped_column(Date)
    periodo_eval_fin: Mapped[date] = mapped_column(Date)
    k_evaluacion: Mapped[int] = mapped_column(SmallInteger)
    recall_at_k: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    precision_at_k: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    f1_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    pr_auc: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    supera_baseline: Mapped[bool | None] = mapped_column(Boolean)
    es_activa: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    entrenado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_ahora)
    fecha_corte_datos: Mapped[date | None] = mapped_column(Date)  # última fecha de datos usada (corte del panel)
    metricas_validacion: Mapped[Any | None] = mapped_column(JSONB)
    metricas_prueba: Mapped[Any | None] = mapped_column(JSONB)
    granularidad: Mapped[str | None] = mapped_column(String(6))


class PrediccionRiesgo(Base):
    __tablename__ = "prediccion_riesgo"
    __table_args__ = (
        UniqueConstraint("id_version_modelo", "id_colonia", "fecha_objetivo", "horizonte", name="uq_prediccion_version_colonia_fecha_horizonte"),
        CheckConstraint(_en("horizonte", ("DIA", "SEMANA", "MES")), name="ck_prediccion_horizonte"),
        CheckConstraint("score_riesgo BETWEEN 0 AND 100", name="ck_prediccion_score"),
        CheckConstraint(_en("nivel_prioridad", ("BAJO", "MODERADO", "ALTO", "MUY_ALTO")), name="ck_prediccion_nivel_prioridad"),
        CheckConstraint("posicion_ranking >= 1", name="ck_prediccion_posicion"),
    )

    id_prediccion: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    id_version_modelo: Mapped[int] = mapped_column(ForeignKey("version_modelo.id_version_modelo"))
    id_colonia: Mapped[int] = mapped_column(ForeignKey("colonia.id_colonia"))
    fecha_objetivo: Mapped[date] = mapped_column(Date)
    horizonte: Mapped[str] = mapped_column(String(6))
    score_riesgo: Mapped[Decimal] = mapped_column(Numeric(5, 2))  # índice de riesgo 0-100
    puntaje: Mapped[float | None] = mapped_column(Double)  # puntaje bruto del modelo
    nivel_prioridad: Mapped[str] = mapped_column(String(10))
    posicion_ranking: Mapped[int] = mapped_column(Integer)
    en_top_k: Mapped[bool] = mapped_column(Boolean)
    variables_influyentes: Mapped[Any | None] = mapped_column(JSONB)
    generada_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=_ahora)
