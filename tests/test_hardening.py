"""Test senza rete: filtro dati personali e protezione degli errori Telegram."""
import unittest
from datetime import date
from unittest.mock import patch
import requests

from albo_monitor.models import Act
from albo_monitor.report import is_sensitive
from albo_monitor.telegram import TelegramError, send_message


class PrivacyHardeningTests(unittest.TestCase):
    def act(self, title):
        return Act("2026000111", title, "Atto amministrativo", "",
                   date(2026,12,11), date(2026,12,26),
                   "https://comune.gualtieri.me.it/albo-pretorio")

    def test_sensitive_individual_cases_are_excluded(self):
        for title in ("Contributo straordinario a nucleo", "Accertamento invalidità",
                      "Risarcimento danni stradali", "Servizi sociali", "Liste elettorali"):
            with self.subTest(title=title):
                self.assertTrue(is_sensitive(self.act(title)))

    def test_identifiers_are_excluded(self):
        self.assertTrue(is_sensitive(self.act("Richiesta a privato@example.org")))
        self.assertTrue(is_sensitive(self.act("Atto riguardante RSSMRA80A01H501U")))

    def test_public_works_not_arbitrarily_excluded(self):
        self.assertFalse(is_sensitive(self.act("Lavori pubblici di manutenzione stradale")))

    def test_failed_telegram_send_does_not_expose_bot_token(self):
        secret = "SECRET-NEVER-LOG"
        with patch("albo_monitor.telegram.requests.post", side_effect=requests.ConnectionError(
                "https://api.telegram.org/bot" + secret + "/sendMessage")):
            try:
                send_message(secret, "1234", "Prova")
            except TelegramError as exc:
                self.assertNotIn(secret, str(exc))
                self.assertIsNone(exc.__cause__)
            else:
                self.fail("Errore Telegram atteso")


if __name__ == "__main__":
    unittest.main()
