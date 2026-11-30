"""Run with: python -m unittest"""
import unittest
from datetime import datetime, timedelta

from web_functions import parse_date_text
from app_interface import App


class ParseDateText(unittest.TestCase):
    def test_every_weekday(self):
        for day in ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
                    "sexta-feira", "sábado", "domingo"]:
            with self.subTest(day=day):
                self.assertEqual(parse_date_text(f"Vencimento: {day}, 15 jun. 2024, 23:59"),
                                 datetime(2024, 6, 15, 23, 59))

    def test_no_due_date(self):
        self.assertIsNone(parse_date_text("Aberto: segunda-feira, 3 jun. 2024, 00:00"))


class ResolveTag(unittest.TestCase):
    def test_open_today_is_pending_not_overdue(self):
        later_today = datetime.now() + timedelta(minutes=5)
        self.assertEqual(App._resolve_tag("Nenhum envio foi feito ainda", later_today), "pendente")

    def test_past_unsubmitted_is_overdue(self):
        self.assertEqual(App._resolve_tag("Nenhum envio", datetime.now() - timedelta(minutes=5)), "atrasado")

    def test_submitted(self):
        self.assertEqual(App._resolve_tag("Enviado para avaliação", datetime(2000, 1, 1)), "enviado")
        self.assertEqual(App._resolve_tag("Enviado com atraso", datetime(2000, 1, 1)), "atrasado")


if __name__ == "__main__":
    unittest.main()
