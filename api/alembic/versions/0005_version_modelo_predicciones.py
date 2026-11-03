"""version_modelo: corte de datos, métricas de validación y prueba, granularidad y HIST_GRADIENT_BOOSTING; prediccion_riesgo: puntaje

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-02 23:30:00
"""
from alembic import op

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

ALGORITMOS = ("BASELINE_PROMEDIO", "REGRESION_LOGISTICA", "RANDOM_FOREST", "POISSON_GLM", "XGBOOST")


def _lista(valores: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in valores)


def upgrade() -> None:
    op.execute("""
        ALTER TABLE version_modelo
            ADD COLUMN fecha_corte_datos date,
            ADD COLUMN metricas_validacion jsonb,
            ADD COLUMN metricas_prueba jsonb,
            ADD COLUMN granularidad varchar(6),
            ADD CONSTRAINT ck_version_modelo_granularidad CHECK (granularidad IN ('DIA', 'SEMANA'))
    """)
    op.execute("ALTER TABLE version_modelo DROP CONSTRAINT ck_version_modelo_algoritmo")
    op.execute(f"ALTER TABLE version_modelo ADD CONSTRAINT ck_version_modelo_algoritmo "
               f"CHECK (nombre_algoritmo IN ({_lista(ALGORITMOS + ('HIST_GRADIENT_BOOSTING',))}))")
    op.execute("ALTER TABLE prediccion_riesgo ADD COLUMN puntaje double precision")  # puntaje bruto del modelo; score_riesgo es el índice 0-100


def downgrade() -> None:
    op.execute("ALTER TABLE prediccion_riesgo DROP COLUMN puntaje")
    op.execute("ALTER TABLE version_modelo DROP CONSTRAINT ck_version_modelo_algoritmo")
    op.execute(f"ALTER TABLE version_modelo ADD CONSTRAINT ck_version_modelo_algoritmo CHECK (nombre_algoritmo IN ({_lista(ALGORITMOS)}))")
    op.execute("""
        ALTER TABLE version_modelo
            DROP CONSTRAINT ck_version_modelo_granularidad,
            DROP COLUMN granularidad,
            DROP COLUMN metricas_prueba,
            DROP COLUMN metricas_validacion,
            DROP COLUMN fecha_corte_datos
    """)
