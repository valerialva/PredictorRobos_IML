"""SC-007 R20 (seguridad): el rol pipeline_ml no puede reescribir las métricas de una versión ni armar SQL con llaves arbitrarias."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from pipeline import predecir as pr
from tests.test_predecir import conexion, fila_de_version  # noqa: F401  (conexion: fixture con rollback)


def _debe_fallar_por_permiso(conexion, sql: str) -> None:
    with pytest.raises(DBAPIError, match="permission denied"):
        with conexion.begin_nested():  # el error no aborta la transacción de la prueba
            conexion.execute(text(sql))


def test_pipeline_ml_no_puede_reescribir_las_metricas_de_una_version(conexion) -> None:
    id_version, _ = pr.registrar_version(conexion, fila_de_version("dia-permisos-1"))
    _debe_fallar_por_permiso(conexion, f"UPDATE version_modelo SET recall_at_k = 0.99 WHERE id_version_modelo = {id_version}")
    _debe_fallar_por_permiso(conexion, f"UPDATE version_modelo SET metricas_prueba = '{{}}' WHERE id_version_modelo = {id_version}")
    _debe_fallar_por_permiso(conexion, f"UPDATE version_modelo SET supera_baseline = true WHERE id_version_modelo = {id_version}")
    _debe_fallar_por_permiso(conexion, "DELETE FROM version_modelo")


def test_pipeline_ml_ya_no_puede_activar_una_version(conexion) -> None:
    """SC-008 L7 (migración 0009, cierra SC-004): activar una versión es de la API (ADMIN_DATOS, con motivo y bitácora), no del pipeline (D9)."""
    id_version, _ = pr.registrar_version(conexion, fila_de_version("dia-permisos-2"))
    _debe_fallar_por_permiso(conexion, f"UPDATE version_modelo SET es_activa = true WHERE id_version_modelo = {id_version}")
    _debe_fallar_por_permiso(conexion, "UPDATE version_modelo SET es_activa = false WHERE es_activa")


def test_el_comando_pipeline_activar_ya_no_existe() -> None:
    with pytest.raises(ImportError):
        from pipeline import activar  # noqa: F401


def test_pipeline_ml_no_puede_leer_la_activacion_ni_la_bitacora(conexion) -> None:
    _debe_fallar_por_permiso(conexion, "SELECT * FROM activacion_modelo")
    _debe_fallar_por_permiso(conexion, "INSERT INTO activacion_modelo (id_corrida, id_usuario, motivo, versiones_activadas, versiones_previas) VALUES (1, 1, 'x', '[]', '[]')")


def test_el_resumen_de_la_corrida_de_predecir_lista_las_versiones_que_se_pueden_activar() -> None:
    r = {"id_version_modelo": 7, "version": "dia-x", "nombre_algoritmo": "BASELINE_PROMEDIO", "creada": True, "filas": 10, "hash_dataset": "h" * 64}
    assert pr.resumen_corrida(r) == {"versiones": [7], "version": "dia-x", "nombre_algoritmo": "BASELINE_PROMEDIO", "creada": True, "filas": 10}


@pytest.mark.parametrize("llave", ["recall_at_k) VALUES (1); DROP TABLE version_modelo; --", "id_version_modelo", "es_activa", "registrada_en"])
def test_registrar_version_rechaza_llaves_que_no_son_columnas_permitidas(conexion, llave: str) -> None:
    fila = fila_de_version("dia-permisos-3") | {llave: 1}
    with pytest.raises(ValueError, match="columnas"):
        pr.registrar_version(conexion, fila)
    assert conexion.execute(text("SELECT count(*) FROM version_modelo WHERE version = 'dia-permisos-3'")).scalar() == 0
