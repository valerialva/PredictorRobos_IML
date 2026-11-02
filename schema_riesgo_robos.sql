-- =====================================================================
-- Riesgo Robos en Leon - Esquema PostgreSQL (Fase 1)
-- Tablas, restricciones, indice y vista (criterios A3 y A4)
-- =====================================================================

-- ---------- Seguridad y auditoria ----------
CREATE TABLE rol (
    id_rol       SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre       VARCHAR(30)  NOT NULL UNIQUE
                 CHECK (nombre IN ('ANALISTA','MANDO','ADMIN_DATOS')),
    descripcion  VARCHAR(200)
);

CREATE TABLE usuario (
    id_usuario       INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_rol           SMALLINT     NOT NULL REFERENCES rol(id_rol),
    correo           VARCHAR(254) NOT NULL UNIQUE,
    nombre_completo  VARCHAR(120) NOT NULL,
    hash_password    VARCHAR(255) NOT NULL,
    activo           BOOLEAN      NOT NULL DEFAULT TRUE,
    creado_en        TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE bitacora_auditoria (
    id_bitacora      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_usuario       INTEGER REFERENCES usuario(id_usuario),   -- NULL: login fallido
    accion           VARCHAR(60)  NOT NULL,
    endpoint         VARCHAR(200) NOT NULL,
    metodo_http      VARCHAR(7)   NOT NULL
                     CHECK (metodo_http IN ('GET','POST','PUT','PATCH','DELETE')),
    codigo_respuesta SMALLINT     NOT NULL CHECK (codigo_respuesta BETWEEN 100 AND 599),
    ip_origen        INET,
    ocurrido_en      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ---------- Catalogos territoriales y de delito ----------
CREATE TABLE colonia (
    id_colonia            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre_oficial        VARCHAR(150) NOT NULL,
    nombre_normalizado    VARCHAR(150) NOT NULL UNIQUE,
    latitud               DOUBLE PRECISION,                    -- centroide de la colonia (punto en el mapa)
    longitud              DOUBLE PRECISION,
    clave_cartografica    VARCHAR(30)  UNIQUE,                 -- pendiente de cartografia validada
    cartografia_validada  BOOLEAN      NOT NULL DEFAULT FALSE,
    activa                BOOLEAN      NOT NULL DEFAULT TRUE,
    CHECK (latitud  BETWEEN 20.80 AND 21.40),                  -- caja envolvente aproximada de Leon
    CHECK (longitud BETWEEN -102.00 AND -101.35),
    CHECK ((latitud IS NULL) = (longitud IS NULL))             -- ambas o ninguna
);

CREATE TABLE colonia_alias (
    id_alias           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_colonia         INTEGER      NOT NULL REFERENCES colonia(id_colonia) ON DELETE CASCADE,
    alias_normalizado  VARCHAR(150) NOT NULL UNIQUE,
    origen             VARCHAR(10)  NOT NULL CHECK (origen IN ('FISCALIA','MANUAL')),
    creado_en          TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE tipo_robo (
    id_tipo_robo  SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    clave         VARCHAR(30) NOT NULL UNIQUE,   -- catalogo cerrado de 7 tipos (ver INSERT)
    nombre        VARCHAR(80) NOT NULL,
    activo        BOOLEAN     NOT NULL DEFAULT TRUE
);

INSERT INTO tipo_robo (clave, nombre) VALUES
 ('CASA_HABITACION','ROBO A CASA HABITACIÓN'),('MOTOCICLETA','ROBO A MOTOCICLETA'),
 ('NEGOCIO','ROBO A NEGOCIO'),('TRANSEUNTE','ROBO A TRANSEÚNTE'),
 ('AUTOPARTES','ROBO DE AUTOPARTES'),('VEHICULO','ROBO DE VEHÍCULO'),('DIVERSOS','ROBOS DIVERSOS');

-- ---------- Carga y datos historicos ----------
CREATE TABLE lote_carga (
    id_lote              INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_usuario           INTEGER      NOT NULL REFERENCES usuario(id_usuario),
    tipo_carga           VARCHAR(8)   NOT NULL CHECK (tipo_carga IN ('FISCALIA','CSV')),
    nombre_archivo       VARCHAR(255) NOT NULL,
    hash_archivo         CHAR(64)     NOT NULL UNIQUE,          -- evita cargar dos veces el mismo archivo
    version_dataset      VARCHAR(30),                           -- se asigna cuando el ETL consolida el dataset
    fecha_corte          DATE,
    registros_leidos     INTEGER      NOT NULL CHECK (registros_leidos     >= 0),
    registros_validos    INTEGER      NOT NULL CHECK (registros_validos    >= 0),
    registros_excluidos  INTEGER      NOT NULL CHECK (registros_excluidos  >= 0),
    estado               VARCHAR(10)  NOT NULL
                         CHECK (estado IN ('RECIBIDO','PROCESANDO','PROCESADO','ERROR')),
    cargado_en           TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CHECK (registros_validos + registros_excluidos <= registros_leidos)
);

CREATE TABLE robo_reportado (
    id_robo        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_lote        INTEGER     REFERENCES lote_carga(id_lote),   -- NULL solo si origen = ENCUESTA
    id_tipo_robo   SMALLINT    NOT NULL REFERENCES tipo_robo(id_tipo_robo),
    id_colonia     INTEGER     REFERENCES colonia(id_colonia),   -- NULL si AMBIGUA o SIN_COLONIA
    fecha_hecho    DATE        NOT NULL,
    fila_origen    INTEGER     CHECK (fila_origen > 0),          -- fila del archivo; NULL en encuesta
    forma_accion   VARCHAR(13) CHECK (forma_accion IN ('CON_VIOLENCIA','SIN_VIOLENCIA')),
    estado_colonia VARCHAR(11) NOT NULL
                   CHECK (estado_colonia IN ('VALIDADA','AMBIGUA','SIN_COLONIA')),
    origen         VARCHAR(8)  NOT NULL CHECK (origen IN ('FISCALIA','CSV','ENCUESTA')),
    eliminado      BOOLEAN     NOT NULL DEFAULT FALSE,           -- borrado logico
    requiere_verificacion BOOLEAN NOT NULL DEFAULT FALSE,        -- SC-001: marca informativa (colonia o fecha dudosas)
    creado_en      TIMESTAMPTZ NOT NULL DEFAULT now(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id_lote, fila_origen),                               -- una fila del archivo = un registro
    CHECK ((estado_colonia = 'VALIDADA') = (id_colonia IS NOT NULL)),
    CHECK ((origen = 'ENCUESTA') = (id_lote IS NULL)),           -- encuesta no tiene archivo; FISCALIA/CSV si
    CHECK ((id_lote IS NULL) = (fila_origen IS NULL)),
    CHECK (origen = 'FISCALIA' OR forma_accion IS NOT NULL)      -- capturas nuevas (CSV/encuesta) siempre la traen
);

-- Historial de cambios (CRUD): quien creo, modifico, elimino o restauro un registro
CREATE TABLE historial_robo (
    id_historial        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_robo             BIGINT       NOT NULL REFERENCES robo_reportado(id_robo),
    id_usuario          INTEGER      NOT NULL REFERENCES usuario(id_usuario),
    accion              VARCHAR(10)  NOT NULL
                        CHECK (accion IN ('CREAR','MODIFICAR','ELIMINAR','RESTAURAR')),
    valores_anteriores  JSONB,
    valores_nuevos      JSONB,
    motivo              VARCHAR(200),
    ocurrido_en         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CHECK (accion <> 'ELIMINAR' OR motivo IS NOT NULL)           -- eliminar exige motivo
);

-- ---------- Modelo y predicciones ----------
CREATE TABLE version_modelo (
    id_version_modelo   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre_algoritmo    VARCHAR(30)  NOT NULL
                        CHECK (nombre_algoritmo IN ('BASELINE_PROMEDIO','REGRESION_LOGISTICA',
                                                    'RANDOM_FOREST','POISSON_GLM','XGBOOST')),
    version             VARCHAR(20)  NOT NULL,
    version_dataset     VARCHAR(30)  NOT NULL,
    variables_usadas    JSONB        NOT NULL,
    hiperparametros     JSONB        NOT NULL,
    umbral_percentil    NUMERIC(4,1) NOT NULL DEFAULT 80.0
                        CHECK (umbral_percentil BETWEEN 50 AND 99),
    periodo_eval_inicio DATE         NOT NULL,
    periodo_eval_fin    DATE         NOT NULL,
    k_evaluacion        SMALLINT     NOT NULL CHECK (k_evaluacion > 0),
    recall_at_k         NUMERIC(5,4) CHECK (recall_at_k    BETWEEN 0 AND 1),
    precision_at_k      NUMERIC(5,4) CHECK (precision_at_k BETWEEN 0 AND 1),
    f1_score            NUMERIC(5,4) CHECK (f1_score       BETWEEN 0 AND 1),
    pr_auc              NUMERIC(5,4) CHECK (pr_auc         BETWEEN 0 AND 1),
    supera_baseline     BOOLEAN,
    es_activa           BOOLEAN      NOT NULL DEFAULT FALSE,
    entrenado_en        TIMESTAMPTZ  NOT NULL DEFAULT now(),
    UNIQUE (nombre_algoritmo, version),
    CHECK (periodo_eval_fin >= periodo_eval_inicio)
);

-- Integridad: solo un modelo activo a la vez
CREATE UNIQUE INDEX ux_version_modelo_activa ON version_modelo (es_activa) WHERE es_activa;

CREATE TABLE prediccion_riesgo (
    id_prediccion        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_version_modelo    INTEGER      NOT NULL REFERENCES version_modelo(id_version_modelo),
    id_colonia           INTEGER      NOT NULL REFERENCES colonia(id_colonia),
    fecha_objetivo       DATE         NOT NULL,                -- inicio del periodo predicho
    horizonte            VARCHAR(6)   NOT NULL CHECK (horizonte IN ('DIA','SEMANA','MES')),
    score_riesgo         NUMERIC(5,2) NOT NULL CHECK (score_riesgo BETWEEN 0 AND 100),
    nivel_prioridad      VARCHAR(10)  NOT NULL
                         CHECK (nivel_prioridad IN ('BAJO','MODERADO','ALTO','MUY_ALTO')),
    posicion_ranking     INTEGER      NOT NULL CHECK (posicion_ranking >= 1),
    en_top_k             BOOLEAN      NOT NULL,
    variables_influyentes JSONB,
    generada_en          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    UNIQUE (id_version_modelo, id_colonia, fecha_objetivo, horizonte)
);

-- =====================================================================
-- A4. OBJETOS DE BASE DE DATOS
-- =====================================================================

-- INDICE: acelera la consulta mas frecuente del dashboard (ranking Top-K de un periodo).
-- La restriccion UNIQUE existente empieza por (version, colonia) y no sirve para ordenar por score.
CREATE INDEX ix_prediccion_ranking
    ON prediccion_riesgo (id_version_modelo, horizonte, fecha_objetivo, score_riesgo DESC);

-- INDICE 2 (listado de accidentes): la pagina CRUD muestra primero los mas recientes y solo registros vigentes.
-- Es un indice parcial: no incluye los eliminados, asi que es mas pequeno y rapido.
CREATE INDEX ix_robo_listado
    ON robo_reportado (fecha_hecho DESC, id_robo DESC)
    WHERE NOT eliminado;

-- VISTA: ranking del modelo activo, con nombres de colonia y sin columnas internas.
CREATE VIEW v_ranking_activo AS
SELECT  p.fecha_objetivo,
        p.horizonte,
        c.nombre_oficial     AS colonia,
        p.score_riesgo,
        p.nivel_prioridad,
        p.posicion_ranking,
        p.en_top_k,
        m.nombre_algoritmo   AS modelo,
        m.version            AS version_modelo,
        m.version_dataset
FROM    prediccion_riesgo p
JOIN    version_modelo    m ON m.id_version_modelo = p.id_version_modelo AND m.es_activa
JOIN    colonia           c ON c.id_colonia        = p.id_colonia;

-- VISTA 2 (listado de accidentes): solo registros vigentes, con nombres de catalogo.
-- La API y el ETL leen de aqui para no olvidar nunca el filtro de borrado logico.
CREATE VIEW v_accidentes_activos AS
SELECT  r.id_robo,
        r.fecha_hecho,
        r.id_tipo_robo,
        t.nombre          AS tipo_robo,
        r.id_colonia,
        c.nombre_oficial  AS colonia,
        r.forma_accion,
        r.estado_colonia,
        r.origen,
        r.creado_en,
        r.actualizado_en,
        r.requiere_verificacion
FROM    robo_reportado r
JOIN    tipo_robo      t ON t.id_tipo_robo = r.id_tipo_robo
LEFT JOIN colonia      c ON c.id_colonia   = r.id_colonia
WHERE   NOT r.eliminado;
