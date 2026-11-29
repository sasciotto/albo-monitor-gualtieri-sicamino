"""Test dell'indice pubblico, senza accesso alla rete."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from albo_monitor.models import Act
from export_web import export, records_for_site, safe_code, safe_link

SOURCE = "https://comune.gualtieri.me.it/albo-pretorio"


class IndexTests(unittest.TestCase):
    def test_codice_titolo_link_e_filtro(self):
        today = date(2026, 11, 29)
        acts = [
            Act("123/2026", "Manutenzione delle strade", "Determina", "", date(2026, 11, 25), date(2026, 12, 5), "https://comune.gualtieri.me.it/atto/123"),
            Act("124/2026", "Pubblicazione di matrimonio", "Avviso", "", date(2026, 11, 25), date(2026, 12, 5), "https://comune.gualtieri.me.it/atto/124"),
            Act("125/2026", "Scaduto", "Delibera", "", date(2026, 11, 1), date(2026, 11, 10), "https://comune.gualtieri.me.it/atto/125"),
            Act("126/2026", "Futuro", "Determina", "", date(2026, 12, 1), date(2026, 12, 10), ""),
            Act("127/2026", "", "Determina", "", date(2026, 11, 25), date(2026, 12, 5), ""),
        ]
        result = records_for_site(acts, SOURCE, today)
        self.assertEqual(result, [{
            "codice": "123/2026",
            "titolo": "Manutenzione delle strade",
            "inizio_pubblicazione": "2026-11-25",
            "fine_pubblicazione": "2026-12-05",
            "link_istituzionale": "https://comune.gualtieri.me.it/atto/123",
        }])

    def test_codice_non_amministrativo_escluso(self):
        self.assertEqual(safe_code("ABC-123"), "")
        self.assertEqual(safe_code("2026001256"), "2026001256")
        today = date(2026, 11, 29)
        acts = [Act("AB-123", "Avviso pubblico", "Avviso", "", today, date(2026, 12, 5), SOURCE)]
        self.assertEqual(records_for_site(acts, SOURCE, today), [])

    def test_link_esterno_non_pubblicato(self):
        self.assertEqual(safe_link("https://example.org/atto", SOURCE), SOURCE)
        self.assertEqual(safe_link("javascript:alert(1)", SOURCE), SOURCE)

    def test_export_minimale_e_indisponibilita(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            today = date.today()
            acts = [Act("451/2026", "Avviso lavori pubblici", "Avviso", "Non pubblicare richiedente", today, today, SOURCE)]
            self.assertEqual(export(out, SOURCE, acts, "ok"), 1)
            data = json.loads((out / "data/albo.json").read_text(encoding="utf-8"))
            self.assertEqual(set(data["pubblicazioni"][0]), {"codice", "titolo", "inizio_pubblicazione", "fine_pubblicazione", "link_istituzionale"})
            self.assertEqual(data["pubblicazioni"][0]["inizio_pubblicazione"], today.isoformat())
            self.assertEqual(data["pubblicazioni"][0]["fine_pubblicazione"], today.isoformat())
            self.assertNotIn("Non pubblicare richiedente", json.dumps(data))
            self.assertEqual(export(out, SOURCE, acts, "non_disponibile"), 0)
            missing = json.loads((out / "data/albo.json").read_text(encoding="utf-8"))
            self.assertEqual(missing["pubblicazioni"], [])


if __name__ == "__main__":
    unittest.main()
