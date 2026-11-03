"""SC-008 L5: evaluación por grupo de horizonte con D21 intacta; 2 pasos de muestra y rejilla corta de HGB en los grupos de varios pasos."""
import numpy as np
import pandas as pd
import pytest

from pipeline import config, horizonte, modelos, reporte
from pipeline import evaluar as ev
from pipeline.etiqueta import etiquetar

GRUPO = {"dia": (2, 7), "semana": (2, 3)}


def panel_sintetico(granularidad: str, colonias: int = 40) -> pd.DataFrame:
    p = pd.date_range("2020-01-01", "2026-08-31", freq="D") if granularidad == "dia" else pd.date_range("2020-01-06", "2026-08-24", freq="7D")
    rng = np.random.default_rng(0)
    malla = pd.MultiIndex.from_product([range(colonias), p], names=["id_colonia", "periodo"]).to_frame(index=False)
    return malla.assign(robos=rng.poisson(np.repeat(np.linspace(0.05, 1.5, colonias), len(p))))


def apiladas(granularidad: str) -> pd.DataFrame:
    return horizonte.variables_por_pasos(etiquetar(panel_sintetico(granularidad), granularidad), granularidad, horizonte.pasos_muestra(GRUPO[granularidad]))


# ---------- muestra de pasos y rejilla corta ----------
def test_la_muestra_son_los_dos_extremos_del_grupo() -> None:
    assert config.PASOS_MUESTRA == 2
    assert horizonte.pasos_muestra((2, 7)) == [2, 7] and horizonte.pasos_muestra((29, 70)) == [29, 70] and horizonte.pasos_muestra((1, 1)) == [1]


def test_los_grupos_de_varios_pasos_usan_rejilla_corta_de_hgb_dentro_de_la_completa() -> None:
    completa = modelos.REJILLAS["HGB"]
    assert modelos.rejilla("HGB", (1, 1)) == completa and len(completa) == 16  # el grupo de un paso conserva la rejilla de D21
    corta = modelos.rejilla("HGB", (2, 7))
    assert 0 < len(corta) <= 4 and all(c in completa for c in corta)
    for nombre in ("POISSON", "LOGISTICA"):  # los otros dos son rápidos: rejilla completa
        assert modelos.rejilla(nombre, (2, 7)) == modelos.REJILLAS[nombre]


# ---------- evaluar con filas apiladas ----------
@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_la_evaluacion_del_grupo_promedia_los_pasos_y_los_reporta_por_separado(granularidad: str) -> None:
    v = apiladas(granularidad)
    baseline = ev.candidatos_baseline(granularidad)["MEDIA_MOVIL" if granularidad == "dia" else "MEDIA_MOVIL_4"]
    r = ev.evaluar(v, granularidad, {"B": baseline})["B"]
    pasos = horizonte.pasos_muestra(GRUPO[granularidad])
    assert sorted(r["por_pasos"]) == pasos
    por_paso = {h: ev.evaluar(v[v["pasos"] == h].drop(columns="pasos"), granularidad, {"B": baseline})["B"]["resumen"] for h in pasos}
    for k in config.KS:  # el resumen del grupo es el promedio de los pasos (todos los periodos tienen positivos)
        esperado = np.mean([por_paso[h][f"recall_at_{k}"] for h in pasos])
        assert r["resumen"][f"recall_at_{k}"] == pytest.approx(esperado)
        for h in pasos:
            assert r["por_pasos"][h][f"recall_at_{k}"] == pytest.approx(por_paso[h][f"recall_at_{k}"])
    assert len(r["por_periodo"]) == (365 if granularidad == "dia" else 52)  # un renglón por periodo, no por periodo y paso


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_el_grupo_no_ve_filas_de_la_prueba_ni_colonias_nuevas(granularidad: str) -> None:
    vistos: list[pd.DataFrame] = []

    def espia(entrenamiento: pd.DataFrame, evaluado: pd.DataFrame) -> pd.Series:
        vistos.append(evaluado)
        return evaluado["baseline_media_movil"]

    ev.evaluar(apiladas(granularidad), granularidad, {"E": espia})
    assert not (vistos[0]["periodo"] >= pd.Timestamp("2026-01-01")).any() and set(vistos[0]["pasos"]) == set(horizonte.pasos_muestra(GRUPO[granularidad]))


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_d21_se_aplica_por_grupo_con_los_mismos_numeros(granularidad: str) -> None:
    v = apiladas(granularidad)
    baselines = ev.candidatos_baseline(granularidad)
    oraculo = lambda entrenamiento, evaluado: evaluado["etiqueta"].astype(float) + evaluado["baseline_aleatorio"] * 0.01  # el mejor posible
    r = ev.evaluar(v, granularidad, {**baselines, "ORACULO": oraculo})
    regla = ev.cumple_regla(r, "ORACULO", tuple(baselines))
    assert regla["cumple"] is True and regla["meses_ganados"] == 12 and regla["meses"] == 12
    assert ev.cumple_regla(r, "ALEATORIO", tuple(baselines))["cumple"] is False  # el azar no gana al mejor baseline del grupo
    assert config.MESES_A_GANAR == 8 and config.KS == (10, 20, 50)  # D21 intacta


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_la_prueba_del_grupo_exige_confirmacion_y_solo_mide_2026(granularidad: str) -> None:
    v = apiladas(granularidad)
    nombre = "MEDIA_MOVIL" if granularidad == "dia" else "MEDIA_MOVIL_4"
    baseline = ev.candidatos_baseline(granularidad)[nombre]
    with pytest.raises(ValueError):
        ev.evaluar_prueba(v, granularidad, {nombre: baseline}, {nombre: 0.5})
    r = ev.evaluar_prueba(v, granularidad, {nombre: baseline}, {nombre: 0.5}, confirmado=True)[nombre]
    assert sorted(r["por_pasos"]) == horizonte.pasos_muestra(GRUPO[granularidad])
    assert r["por_periodo"].index.min() >= pd.Timestamp("2026-01-01")


# ---------- modelo oficial y reporte por grupo ----------
def test_el_modelo_oficial_de_cada_grupo_va_en_su_propio_archivo(tmp_path) -> None:
    modelos.guardar_oficial("dia", {"modelo": "HGB", "parametros": {}}, tmp_path, hash_dataset="h" * 64, grupo=(2, 7))
    modelos.guardar_oficial("dia", {"modelo": "MEDIA_MOVIL", "parametros": {}}, tmp_path, grupo=(8, 14))
    assert (tmp_path / "oficial_dia_2-7.json").exists() and (tmp_path / "oficial_dia_8-14.json").exists() and not (tmp_path / "oficial_dia.json").exists()
    assert modelos.leer_oficial("dia", tmp_path, grupo=(2, 7))["modelo"] == "HGB" and modelos.leer_oficial("dia", tmp_path, grupo=(8, 14))["modelo"] == "MEDIA_MOVIL"
    assert modelos.ruta_artefacto(tmp_path, "dia", "HGB", "a" * 64, {}, grupo=(2, 7)) != modelos.ruta_artefacto(tmp_path, "dia", "HGB", "a" * 64, {}, grupo=(8, 14))


def test_un_grupo_sin_candidato_que_cumpla_deja_su_baseline_sin_afectar_a_los_otros() -> None:
    cumple, no_cumple = {"HGB": {"cumple": True, "promedio_candidato": 0.4}}, {"HGB": {"cumple": False, "promedio_candidato": 0.2}}
    assert modelos.decidir_oficial(cumple, {"HGB": {"max_iter": 100}}, "MEDIA_MOVIL")["modelo"] == "HGB"
    assert modelos.decidir_oficial(no_cumple, {"HGB": {}}, "MEDIA_MOVIL")["modelo"] == "MEDIA_MOVIL"


def test_la_importancia_de_variables_acepta_filas_apiladas() -> None:
    v = apiladas("semana")
    v = v[(v["periodo"] >= "2025-01-01") & (v["periodo"] <= "2025-12-31")].dropna()
    pred = lambda X: pd.Series(X["rezago_1"].to_numpy(dtype=float), index=X.index)
    modelos_con_pasos = modelos.columnas_modelo("semana", con_pasos=True)
    r = modelos.importancia_permutacion(pred, v, "semana", repeticiones=1, con_pasos=True)
    assert list(r["variable"].sort_values()) == sorted(modelos_con_pasos)


def test_el_reporte_del_grupo_trae_su_titulo_y_la_degradacion_por_paso() -> None:
    por_pasos = {2: {f"recall_at_{k}": 0.4 for k in config.KS}, 7: {f"recall_at_{k}": 0.3 for k in config.KS}}
    texto = reporte.tabla_por_pasos({"HGB": {"por_pasos": por_pasos}, "MEDIA_MOVIL": {"por_pasos": por_pasos}})
    assert "| Pasos |" in texto and "| 2 |" in texto and "| 7 |" in texto and "HGB" in texto
    assert reporte.titulo_grupo("dia", (2, 7)).endswith("2 a 7 pasos") and reporte.titulo_grupo("dia", (1, 1)) == reporte.TITULOS["dia"]
