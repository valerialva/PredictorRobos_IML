"""Candidatos (docs/ml/reporte_modelos.md): Poisson sobre el conteo e HistGradientBoosting sobre la etiqueta."""
import numpy as np
import pandas as pd
import pytest

from pipeline import baseline as bl
from pipeline import config
from pipeline import evaluar as ev
from pipeline import modelos
from pipeline.etiqueta import etiquetar
from pipeline.variables import agregar_largas, columnas_largas, columnas_variables, construir_variables, descartar_sin_historia

PARAMETROS = {"POISSON": {"alpha": 0.01}, "HGB": {"max_iter": 10, "learning_rate": 0.2, "max_leaf_nodes": 7, "class_weight": None},
              "LOGISTICA": {"C": 1.0}, "HGB_POISSON": {"max_iter": 10, "learning_rate": 0.2, "max_leaf_nodes": 7}}
CANDIDATOS = ("POISSON", "HGB", "LOGISTICA", "HGB_POISSON")


def periodos(granularidad: str) -> pd.Series:
    if granularidad == "dia":
        return pd.Series(pd.date_range("2020-01-01", "2026-08-31", freq="D"))
    return pd.Series(pd.date_range("2020-01-06", "2026-08-24", freq="7D"))  # lunes


def preparar(granularidad: str, colonias: int = 60) -> pd.DataFrame:
    """Variables y baselines de un panel sintético con colonias más y menos peligrosas (la historia predice)."""
    p = periodos(granularidad)
    malla = pd.MultiIndex.from_product([range(colonias), p], names=["id_colonia", "periodo"]).to_frame(index=False)
    ritmo = np.repeat(np.linspace(0.05, 1.5, colonias), len(p))
    panel = etiquetar(malla.assign(robos=np.random.default_rng(0).poisson(ritmo)), granularidad)
    variables = agregar_largas(bl.agregar_baselines(construir_variables(panel, granularidad), panel, granularidad), panel, granularidad)
    return descartar_sin_historia(variables, granularidad)[0]


def partes(variables: pd.DataFrame, granularidad: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    etiquetas = ev.particion(variables["periodo"], granularidad)
    return variables[etiquetas == "entrenamiento"], variables[etiquetas == "validacion"]


# ---------- los candidatos aprenden y no se ven datos de D ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
@pytest.mark.parametrize("nombre", CANDIDATOS)
def test_el_candidato_supera_al_azar_en_validacion(nombre: str, granularidad: str) -> None:
    candidato = modelos.candidato(nombre, granularidad, PARAMETROS[nombre], {})
    resultados = ev.evaluar(preparar(granularidad), granularidad, {nombre: candidato, "ALEATORIO": lambda e, p: p["baseline_aleatorio"]})
    assert ev.promedio_recall(resultados[nombre]) > 1.1 * ev.promedio_recall(resultados["ALEATORIO"])


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
@pytest.mark.parametrize("nombre", CANDIDATOS)
def test_la_misma_semilla_da_el_mismo_resultado(nombre: str, granularidad: str) -> None:
    entrenamiento, evaluado = partes(preparar(granularidad), granularidad)
    a = modelos.candidato(nombre, granularidad, PARAMETROS[nombre], {})(entrenamiento, evaluado)
    b = modelos.candidato(nombre, granularidad, PARAMETROS[nombre], {})(entrenamiento, evaluado)
    assert np.array_equal(a.to_numpy(), b.to_numpy())


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
@pytest.mark.parametrize("nombre", CANDIDATOS)
def test_ningun_modelo_recibe_columnas_de_d_o_posteriores(nombre: str, granularidad: str) -> None:
    entrenamiento, evaluado = partes(preparar(granularidad), granularidad)
    registro: dict = {}
    candidato = modelos.candidato(nombre, granularidad, PARAMETROS[nombre], registro)
    puntaje = candidato(entrenamiento, evaluado)
    assert registro["columnas"] == modelos.columnas_modelo(granularidad) == [*columnas_variables(granularidad), *columnas_largas(granularidad)]  # D18 + memoria larga (D30)
    assert not {"robos", "etiqueta", "periodo", "id_colonia"} & set(registro["columnas"])  # ni el objetivo ni la identidad
    alterado = evaluado.assign(robos=999, etiqueta=1 - evaluado["etiqueta"])  # lo que pasa en D cambia por completo
    assert np.array_equal(puntaje.to_numpy(), candidato(entrenamiento, alterado).to_numpy())


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_entrena_sin_las_filas_sin_historia_y_guarda_tiempo_y_parametros(granularidad: str) -> None:
    variables = preparar(granularidad)
    crudo = variables[ev.particion(variables["periodo"], granularidad) == "entrenamiento"]
    registro: dict = {}
    ev.evaluar(variables, granularidad, {"HGB": modelos.candidato("HGB", granularidad, PARAMETROS["HGB"], registro)})
    assert registro["filas_entrenamiento"] == len(crudo.dropna(subset=columnas_variables(granularidad)))
    assert registro["parametros"] == PARAMETROS["HGB"] and registro["semilla"] == config.SEMILLA
    assert registro["tiempo_entrenamiento_s"] >= 0 and registro["periodo_entrenamiento"][1] <= "2024-12-31"


def test_los_estimadores_usan_la_semilla_y_no_paran_antes_de_tiempo() -> None:
    hgb = modelos.crear("HGB", "dia", PARAMETROS["HGB"])
    assert hgb.get_params()["random_state"] == config.SEMILLA
    assert hgb.get_params()["early_stopping"] is False  # el corte interno al azar mezclaría fechas y haría que max_iter no cuente


# ---------- rejilla pequeña ----------
def test_la_rejilla_es_pequena_y_cada_combinacion_crea_un_estimador() -> None:
    assert {n: len(r) for n, r in modelos.REJILLAS.items()} == {"POISSON": 5, "HGB": 16, "LOGISTICA": 4, "HGB_POISSON": 4}
    for nombre, rejilla in modelos.REJILLAS.items():
        for combinacion in rejilla:
            for g in config.GRANULARIDADES:
                modelos.crear(nombre, g, combinacion)


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_la_busqueda_usa_solo_validacion_y_elige_por_recall(granularidad: str) -> None:
    rejilla = [{"alpha": 0.0001}, {"alpha": 10.0}]
    resultado = modelos.buscar(preparar(granularidad), granularidad, "POISSON", rejilla)
    assert len(resultado) == 2 and {"parametros", "promedio_recall", "tiempo_entrenamiento_s"} <= set(resultado.columns)
    assert resultado.iloc[0]["promedio_recall"] == resultado["promedio_recall"].max()  # ordenada: la mejor primero


# ---------- importancia por permutación en validación ----------
def test_la_importancia_por_permutacion_detecta_la_variable_que_usa_el_modelo() -> None:
    _, evaluado = partes(preparar("dia"), "dia")
    usa_suma_14 = lambda X: X["suma_14"].astype(float)
    imp = modelos.importancia_permutacion(usa_suma_14, evaluado, "dia", repeticiones=3).set_index("variable")
    assert imp.loc["suma_14", "caida_media"] > 0.01  # sin ella, el ranking empeora
    assert imp.loc["mes", "caida_media"] == 0 and imp.loc["rezago_28", "caida_media"] == 0  # el modelo no las usa
    assert imp.index[0] == "suma_14" and set(imp.index) == set(modelos.columnas_modelo("dia"))
    otra = modelos.importancia_permutacion(usa_suma_14, evaluado, "dia", repeticiones=3).set_index("variable")
    pd.testing.assert_frame_equal(imp, otra)  # misma semilla, mismo resultado


# ---------- quién avanza (D21) ----------
def test_avanza_el_que_cumple_con_mayor_promedio_y_si_ninguno_cumple_se_queda_el_baseline() -> None:
    reglas = {"A": {"cumple": True, "promedio_candidato": 0.13}, "B": {"cumple": True, "promedio_candidato": 0.15},
              "C": {"cumple": False, "promedio_candidato": 0.20}}  # C tiene el mayor promedio pero no cumple
    assert modelos.elegir_modelo(reglas) == "B"
    assert modelos.elegir_modelo({"C": reglas["C"]}) is None  # None: el baseline sigue como modelo oficial


# ---------- modelo oficial ----------
def test_el_modelo_oficial_es_el_que_cumple_o_el_mejor_baseline(tmp_path) -> None:
    parametros = {"HGB": {"max_iter": 100}, "POISSON": {"alpha": 0.1}}
    cumple = {"HGB": {"cumple": True, "promedio_candidato": 0.2}, "POISSON": {"cumple": False, "promedio_candidato": 0.3}}
    assert modelos.decidir_oficial(cumple, parametros, "MEDIA_MOVIL") == {"modelo": "HGB", "parametros": {"max_iter": 100}, "mejor_baseline": "MEDIA_MOVIL"}
    ninguno = {"HGB": {"cumple": False, "promedio_candidato": 0.2}}
    assert modelos.decidir_oficial(ninguno, parametros, "MEDIA_MOVIL") == {"modelo": "MEDIA_MOVIL", "parametros": {}, "mejor_baseline": "MEDIA_MOVIL"}
    modelos.guardar_oficial("dia", {"modelo": "HGB", "parametros": {"max_iter": 100}, "mejor_baseline": "MEDIA_MOVIL"}, tmp_path)
    assert modelos.leer_oficial("dia", tmp_path) == {"modelo": "HGB", "parametros": {"max_iter": 100}, "mejor_baseline": "MEDIA_MOVIL"}
