import pytest

from pipeline import config, db


def test_umbral_percentil_coincide_con_decisiones() -> None:
    assert config.UMBRAL_PERCENTIL == 80


@pytest.mark.parametrize("granularidad", config.GRANULARIDADES)
def test_granularidad_valida(granularidad: str) -> None:
    assert config.validar_granularidad(granularidad) == granularidad


def test_granularidad_invalida() -> None:
    with pytest.raises(ValueError):
        config.validar_granularidad("mes")


def test_engine_sin_database_url_falla(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "DATABASE_URL", "")
    with pytest.raises(RuntimeError):
        db.crear_engine()
