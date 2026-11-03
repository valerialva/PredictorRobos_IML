import pandas as pd
import pytest

from pipeline import config
from pipeline import evaluar as ev
from pipeline import reporte as rp


def resultados_de_juguete() -> dict[str, dict]:
    """Resultado de `evaluar` para 3 semanas (lunes) de dos meses y dos trimestres, con 10 colonias."""
    filas = []
    for fecha, positivos in (("2025-03-24", [0, 1, 5]), ("2025-03-31", [0, 4, 5]), ("2025-04-07", [0, 1])):
        filas.append(pd.DataFrame({"periodo": pd.Timestamp(fecha), "id_colonia": range(10), "puntaje": [float(10 - c) for c in range(10)],
                                   "etiqueta": [int(c in positivos) for c in range(10)]}))
    datos = pd.concat(filas)
    por_periodo = ev.metricas_por_periodo(datos)
    r = {"resumen": ev.resumir(por_periodo), "por_periodo": por_periodo, "por_mes": ev.resumir_por_mes(por_periodo),
         "por_trimestre": ev.resumir_por_trimestre(por_periodo), "umbral": 5.0, "f1": ev.f1_con_umbral(datos, 5.0), "pr_auc": ev.pr_auc(datos)}
    return {"MEDIA_MOVIL_4": r, "ALEATORIO": r}


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_la_seccion_trae_resumen_por_mes_y_por_trimestre(granularidad: str) -> None:
    texto = rp.seccion(granularidad, resultados_de_juguete(), corte="2026-08-31", hash_dataset="abc123def456789")
    assert texto.startswith("## " + ("Día" if granularidad == "dia" else "Semana"))
    for titulo in ("### Resumen", "### Por mes", "### Por trimestre"):
        assert titulo in texto
    assert "MEDIA_MOVIL_4" in texto and "ALEATORIO" in texto
    assert texto.count("| 2025-03 |") == 2 and texto.count("| 2025-T1 |") == 2 and texto.count("| 2025-T2 |") == 2  # una fila por baseline
    assert "abc123def456" in texto and "2026-08-31" in texto


def test_la_seccion_semanal_trae_una_fila_por_semana_y_baseline_y_la_diaria_no() -> None:
    semana = rp.seccion("semana", resultados_de_juguete(), corte="2026-08-31", hash_dataset="x" * 16)
    assert "### Por semana (lunes)" in semana and semana.count("| 2025-03-24 |") == 2 and semana.count("| 2025-04-07 |") == 2
    dia = rp.seccion("dia", resultados_de_juguete(), corte="2026-08-31", hash_dataset="x" * 16)
    assert "### Por día" not in dia and "| 2025-03-24 |" not in dia  # 365 filas por baseline: solo se resume por mes y trimestre


def test_el_reporte_completo_tiene_un_apartado_por_granularidad() -> None:
    secciones = {g: rp.seccion(g, resultados_de_juguete(), corte="2026-08-31", hash_dataset="x" * 16) for g in config.GRANULARIDADES}
    completo = rp.documento(secciones)
    assert completo.index("## Día") < completo.index("## Semana")
    assert completo.count("## Día") == 1 and completo.count("## Semana") == 1


# ---------- reporte de modelos ----------
def resultados_de_modelos() -> dict[str, dict]:
    base = resultados_de_juguete()["MEDIA_MOVIL_4"]
    return {"MEDIA_MOVIL_4": base, "POISSON": {**base, "tiempo_entrenamiento_s": 1.5}, "HGB": {**base, "tiempo_entrenamiento_s": 20.0}}


def test_la_seccion_de_modelos_compara_por_k_por_mes_con_regla_importancia_y_busqueda() -> None:
    regla = {"cumple": False, "mejor_baseline": "MEDIA_MOVIL_4", "promedio_candidato": 0.12, "promedio_baseline": 0.15,
             "meses_ganados": 5, "meses": 12}
    importancia = pd.DataFrame({"variable": ["suma_14", "mes"], "caida_media": [0.05, 0.0], "caida_desv": [0.004, 0.0]})
    busqueda = {"HGB": pd.DataFrame({"parametros": [{"max_iter": 100}], "promedio_recall": [0.12], "tiempo_entrenamiento_s": [20.0]})}
    texto = rp.seccion_modelos("semana", resultados_de_modelos(), {"HGB": regla}, importancia, "HGB", busqueda)
    for titulo in ("## Semana", "### Comparación por K", "### Comparación por mes", "### Regla de selección (D21)",
                   "### Importancia de variables (permutación en validación)", "### Búsqueda de hiperparámetros"):
        assert titulo in texto
    assert all(nombre in texto for nombre in ("MEDIA_MOVIL_4", "POISSON", "HGB", "suma_14"))
    assert "No cumple" in texto and "5 de 12" in texto
    assert texto.count("| 2025-03 |") == 1  # una fila por mes con una columna por modelo
