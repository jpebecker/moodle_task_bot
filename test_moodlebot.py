"""Run with: python -m unittest"""
import unittest
from datetime import datetime, timedelta

from web_functions import parse_date_text
from app_interface import App, format_due, status_label, time_left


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
        self.assertEqual(App._resolve_tag("Enviado com atraso", datetime(2000, 1, 1)), "enviado")

    def test_unknown_status_needs_attention(self):
        self.assertEqual(App._resolve_tag("Erro ao obter status", datetime(2999, 1, 1)), "atrasado")
        self.assertEqual(status_label("Erro ao obter status", "atrasado"), "?  Sem status")
        self.assertEqual(status_label("Enviado com atraso", "enviado"), "✓  Enviada com atraso")


class Formatting(unittest.TestCase):
    now = datetime(2026, 11, 30, 10, 0)

    def test_time_left(self):
        cases = [(timedelta(minutes=0), "em 1 min"), (timedelta(minutes=59), "em 59 min"),
                 (timedelta(hours=5), "em 5 h"), (timedelta(days=1), "em 1 dia"),
                 (timedelta(days=9, hours=3), "em 9 dias"), (-timedelta(days=1), "há 1 dia"),
                 (-timedelta(minutes=30), "há 30 min")]
        for delta, expected in cases:
            with self.subTest(delta=delta):
                self.assertEqual(time_left(self.now + delta, self.now), expected)

    def test_format_due_adds_year_only_when_different(self):
        self.assertEqual(format_due(datetime(2026, 12, 4, 23, 59), self.now), "sex 04/12 · 23:59")
        self.assertEqual(format_due(datetime(2027, 1, 4, 8, 0), self.now), "seg 04/01/2027 · 08:00")


if __name__ == "__main__":
    unittest.main()
