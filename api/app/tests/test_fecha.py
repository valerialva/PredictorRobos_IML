"""R10: «fecha futura» se mide con la fecha de México (UTC-6), no con la de UTC del contenedor.
Correr: docker compose exec api python -m unittest app.tests.test_fecha"""
import unittest
from datetime import date, datetime, timezone

from app.schemas import fecha_valida_en, hoy_mx

# 20:00 del 3-nov en León = 02:00 UTC del 4-nov: ahí `date.today()` del contenedor ya dice «mañana».
RELOJ = datetime(2026, 11, 4, 2, 0, tzinfo=timezone.utc)


class FechaMexico(unittest.TestCase):
    def test_hoy_mx_a_las_20_horas_locales_es_el_dia_anterior_al_de_utc(self) -> None:
        self.assertEqual(hoy_mx(RELOJ), date(2026, 11, 3))

    def test_hoy_mx_a_medianoche_utc_sigue_siendo_el_dia_anterior(self) -> None:
        self.assertEqual(hoy_mx(datetime(2026, 11, 4, 5, 59, tzinfo=timezone.utc)), date(2026, 11, 3))
        self.assertEqual(hoy_mx(datetime(2026, 11, 4, 6, 0, tzinfo=timezone.utc)), date(2026, 11, 4))

    def test_el_dia_de_utc_ya_es_futuro_para_mexico(self) -> None:
        with self.assertRaises(ValueError):
            fecha_valida_en(date(2026, 11, 4), RELOJ)

    def test_el_dia_local_es_valido(self) -> None:
        self.assertEqual(fecha_valida_en(date(2026, 11, 3), RELOJ), date(2026, 11, 3))


if __name__ == "__main__":
    unittest.main()
