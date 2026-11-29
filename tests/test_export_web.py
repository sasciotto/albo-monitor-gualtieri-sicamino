"""Test del portale e dello storico, senza accesso alla rete."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from albo_monitor.models import Act
from export_web import (
    SOURCE, archive_for_site, category_for, export, load_history,
    merge_history, records_for_site, safe_code, safe_link
)


class WebsiteTests(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 11, 29)
        self.acts = [
            Act("123/2026", "Manutenzione delle strade", "Determina", "", date(2026, 11, 25), date(2026, 12, 5), "https://comune.gualtieri.me.it/atto/123"),
            Act("124/2026", "Pubblicazione di matrimonio", "Avviso", "", date(2026, 11, 25), date(2026, 12, 5), SOURCE),
            Act("125/2026", "Scaduto", "Delibera", "", date(2026, 11, 1), date(2026, 11, 10), SOURCE),
        ]

    def test_current_filters(self):
        rows = records_for_site(self.acts, SOURCE, self.today)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["titolo"], "Manutenzione delle strade")
        self.assertEqual(rows[0]["fine_pubblicazione"], "2026-12-05")

    def test_history_without_original_titles(self):
        history = merge_history([], self.acts, SOURCE, self.today)
        self.assertEqual({x["codice"] for x in history}, {"123/2026", "125/2026"})
        self.assertNotIn("titolo", history[0])
        current = records_for_site(self.acts, SOURCE, self.today)
        archive = archive_for_site(history, current, self.today)
        expired = next(x for x in archive if x["codice"] == "125/2026")
        self.assertNotEqual(expired["titolo"], "Scaduto")
        self.assertEqual(expired["stato"], "concluso")
        active = next(x for x in archive if x["codice"] == "123/2026")
        self.assertEqual(active["titolo"], "Manutenzione delle strade")

    def test_cumulative_history(self):
        today = date(2026, 11, 29)
        old = [{"codice":"100/2026","categoria":"Avviso","argomento":"Attività amministrativa",
                "inizio_pubblicazione":"2026-10-01","fine_pubblicazione":"2026-10-20",
                "link_istituzionale":SOURCE}]
        merged = merge_history(old, self.acts, SOURCE, today)
        self.assertEqual(len(merged), 3)
        self.assertIn("100/2026", {x["codice"] for x in merged})

    def test_export_persists_minimum(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            hist = out / "archive/index.json"
            count = export(out / "site", SOURCE, self.acts, "ok", hist, self.today)
            self.assertEqual(count, 1)
            raw = hist.read_text(encoding="utf-8")
            self.assertNotIn("Manutenzione delle strade", raw)
            self.assertNotIn("Pubblicazione di matrimonio", raw)
            self.assertEqual(len(load_history(hist)), 2)
            result = json.loads((out/"site/data/albo.json").read_text(encoding="utf-8"))
            self.assertEqual(len(result["pubblicazioni"]), 1)
            self.assertEqual(len(result["archivio"]), 2)
            count = export(out/"site", SOURCE, [], "non_disponibile", hist, self.today)
            self.assertEqual(count, 0)
            result = json.loads((out/"site/data/albo.json").read_text(encoding="utf-8"))
            self.assertEqual(result["pubblicazioni"], [])
            self.assertEqual(len(result["archivio"]), 2)

    def test_safe_source_and_code(self):
        self.assertEqual(safe_code("ABC-123"), "")
        self.assertEqual(safe_code("123/2026"), "123/2026")
        self.assertEqual(safe_link("https://example.org/atto", SOURCE), SOURCE)
        self.assertEqual(safe_link("javascript:alert(1)", SOURCE), SOURCE)
        self.assertEqual(category_for("Deliberazione di Giunta"), "Deliberazione")


if __name__ == "__main__":
    unittest.main()
