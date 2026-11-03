"""SC-007: R16 (hash del dataset), R17 (la prueba se mide una vez, con la versión como llave) y R19 (semilla y hash junto a cada resultado)."""
import hashlib

import pandas as pd
import pytest
from sqlalchemy import text

from pipeline import config
from pipeline import diagnostico as dg
from pipeline import evaluar as ev
from pipeline import modelos
from pipeline import predecir as pr
from pipeline import reporte as rp
from pipeline.panel import hash_panel, hash_panel_v1
from tests.test_diagnostico import PANEL
from tests.test_predecir import conexion, fila_de_version, panel_sintetico  # noqa: F401  (conexion: fixture con rollback)
from tests.test_reporte import resultados_de_juguete


# ---------- R16: el hash no depende de la etiqueta y sí de los nombres de columna ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_el_hash_es_el_mismo_con_y_sin_etiqueta(granularidad: str) -> None:
    etiquetado = panel_sintetico(granularidad, colonias=3)
    assert hash_panel(etiquetado) == hash_panel(etiquetado.drop(columns="etiqueta"))


def test_el_hash_cambia_si_cambia_el_nombre_de_una_columna() -> None:
    a = pd.DataFrame({"x": [1, 2, 3]})
    assert hash_panel(a) != hash_panel(a.rename(columns={"x": "y"}))


def test_el_hash_anterior_sigue_disponible_para_reconocer_las_versiones_viejas() -> None:
    etiquetado = panel_sintetico("dia", colonias=3)
    esperado = hashlib.sha256(pd.util.hash_pandas_object(etiquetado, index=False).to_numpy().tobytes()).hexdigest()
    assert hash_panel_v1(etiquetado) == esperado != hash_panel(etiquetado)


# ---------- R16/R17: versión nueva con hash_algoritmo; una versión con el hash viejo se reutiliza y no se vuelve a medir ----------
OFICIAL = {"modelo": "MEDIA_MOVIL_4", "parametros": {}}


def _ejecutar(conexion, panel, tmp_path, monkeypatch, **extra):
    llamadas: list[int] = []
    original = ev.evaluar_prueba
    monkeypatch.setattr(ev, "evaluar_prueba", lambda *a, **k: (llamadas.append(1), original(*a, **k))[1])
    ids = [r[0] for r in conexion.execute(text("SELECT DISTINCT id_colonia FROM v_accidentes_activos WHERE id_colonia IS NOT NULL ORDER BY 1 LIMIT 30"))]
    panel = panel or panel_sintetico("semana", ids, len(ids))
    return panel, llamadas, lambda oficial=OFICIAL, **kw: pr.ejecutar(conexion, panel, "semana", oficial, "2026-08-31", tmp_path, **extra, **kw)


def test_una_version_nueva_guarda_hash_algoritmo_2_y_el_hash_sin_etiqueta(conexion, tmp_path, monkeypatch) -> None:
    panel, _, correr = _ejecutar(conexion, None, tmp_path, monkeypatch, decidido=OFICIAL)
    r = correr()
    version = pr.leer_version(conexion, r["nombre_algoritmo"], r["version"])
    assert version["hiperparametros"]["hash_algoritmo"] == 2
    assert version["hiperparametros"]["hash_dataset"] == hash_panel(panel) == hash_panel(panel.drop(columns="etiqueta"))


def test_una_version_con_el_hash_viejo_se_reutiliza_y_no_se_vuelve_a_medir_la_prueba(conexion, tmp_path, monkeypatch) -> None:
    panel, llamadas, correr = _ejecutar(conexion, None, tmp_path, monkeypatch, decidido=OFICIAL)
    with monkeypatch.context() as m:  # así se registraron las versiones 34 y 35: con el hash anterior
        m.setattr(pr, "hash_panel", hash_panel_v1)
        r1 = correr()
    viejo = pr.identificador(hash_panel_v1(panel), OFICIAL["modelo"], OFICIAL["parametros"], "semana")
    assert r1["creada"] and r1["version"] == viejo and len(llamadas) == 1
    antes = conexion.execute(text("SELECT count(*) FROM version_modelo")).scalar()
    r2 = correr()  # ahora con el hash nuevo
    assert not r2["creada"] and r2["id_version_modelo"] == r1["id_version_modelo"] and r2["version"] == viejo
    assert len(llamadas) == 1  # la prueba no se mide otra vez
    assert conexion.execute(text("SELECT count(*) FROM version_modelo")).scalar() == antes  # no se registró otra versión


def test_no_se_mide_la_prueba_de_un_modelo_distinto_del_decidido(conexion, tmp_path, monkeypatch) -> None:
    _, llamadas, correr = _ejecutar(conexion, None, tmp_path, monkeypatch, decidido=OFICIAL)
    antes = conexion.execute(text("SELECT count(*) FROM version_modelo")).scalar()
    with pytest.raises(ValueError, match="decidido"):
        correr({"modelo": "POISSON", "parametros": {"alpha": 0.1}})
    with pytest.raises(ValueError, match="decidido"):
        correr({"modelo": OFICIAL["modelo"], "parametros": {"alpha": 0.5}})  # el mismo modelo con otros parámetros tampoco
    assert llamadas == [] and conexion.execute(text("SELECT count(*) FROM version_modelo")).scalar() == antes


# ---------- R19: artefactos con hash y parámetros; oficial_<g>.json con hash y semilla; predecir avisa si los datos cambiaron ----------
def test_el_artefacto_se_nombra_con_el_hash_y_los_parametros(tmp_path) -> None:
    ruta = modelos.ruta_artefacto(tmp_path, "dia", "HGB", "h" * 64, {"max_iter": 100})
    assert ruta.parent == tmp_path and ruta.suffix == ".joblib" and ruta.name.startswith("dia_HGB_" + "h" * 12)
    assert ruta == modelos.ruta_artefacto(tmp_path, "dia", "HGB", "h" * 64, {"max_iter": 100})
    assert ruta != modelos.ruta_artefacto(tmp_path, "dia", "HGB", "h" * 64, {"max_iter": 300})  # dos parametrizaciones no se pisan
    assert ruta != modelos.ruta_artefacto(tmp_path, "dia", "HGB", "g" * 64, {"max_iter": 100})


def test_oficial_guarda_el_hash_y_la_semilla_de_la_decision(tmp_path) -> None:
    modelos.guardar_oficial("dia", {"modelo": "HGB", "parametros": {}, "mejor_baseline": "MEDIA_MOVIL"}, tmp_path, hash_dataset="h" * 64)
    leido = modelos.leer_oficial("dia", tmp_path)
    assert leido["hash_dataset"] == "h" * 64 and leido["semilla"] == config.SEMILLA


def test_predecir_se_niega_a_usar_una_decision_tomada_con_otros_datos() -> None:
    assert pr.verificar_oficial({"modelo": "HGB", "hash_dataset": "a" * 64}, "a" * 64) is True
    assert pr.verificar_oficial({"modelo": "HGB"}, "a" * 64) is False  # decisión vieja sin hash: no hay con qué comparar (se avisa)
    with pytest.raises(ValueError, match="pipeline.modelos"):
        pr.verificar_oficial({"modelo": "HGB", "hash_dataset": "a" * 64}, "b" * 64)


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_los_reportes_y_la_salida_de_evaluar_imprimen_la_semilla(granularidad: str) -> None:
    semilla = f"Semilla {config.SEMILLA}"
    assert semilla in rp.seccion(granularidad, resultados_de_juguete(), corte="2026-08-31", hash_dataset="x" * 16)
    assert semilla in dg.seccion(granularidad, dg.dispersion(PANEL, granularidad), "2026-08-31", "x" * 16)
    assert f"semilla={config.SEMILLA}" in ev.encabezado(granularidad, "2026-08-31", "x" * 16, 0)
