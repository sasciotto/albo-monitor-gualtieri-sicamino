"""Test del portale e dello storico, senza accesso alla rete."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from albo_monitor.models import Act
from export_web import (
    SOURCE, archive_for_site, category_for, export, load_history,
    merge_history, records_for_site, safe_code, safe_link,
    parse_act_date, valid_issue_date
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

    def test_data_atto_distinta_dalla_pubblicazione(self):
        html = '<html><body><dl><dt>Inizio pubblicazione:</dt><dd>27/11/2026</dd><dt>Data atto</dt><dd>25/11/2026</dd></dl></body></html>'
        self.assertEqual(parse_act_date(html), "2026-11-25")
        self.assertIsNone(parse_act_date("<html>Inizio pubblicazione: 27/11/2026</html>"))
        self.assertIsNone(valid_issue_date("non una data", self.today))

    def test_data_emissione_nello_storico(self):
        date_by_key = {("123/2026", "2026-11-25"): "2026-11-24"}
        current = records_for_site(self.acts, SOURCE, self.today, date_by_key)
        self.assertEqual(current[0]["data_emissione"], "2026-11-24")
        archive = merge_history([], self.acts, SOURCE, self.today, date_by_key)
        self.assertEqual(next(x for x in archive if x["codice"] == "123/2026")["data_emissione"], "2026-11-24")
        older = merge_history(archive, self.acts, SOURCE, self.today, {})
        self.assertEqual(next(x for x in older if x["codice"] == "123/2026")["data_emissione"], "2026-11-24")


    def test_history_url_is_minimized_but_active_link_is_preserved(self):
        detailed = "https://comune.gualtieri.me.it/albo-pretorio/tipologie/123/pubblicazioni/456-nominativo-descrittivo"
        act = Act("130/2026", "Manutenzione impianti comunali", "Determina", "",
                  date(2026, 11, 25), date(2026, 12, 5), detailed)
        history = merge_history([], [act], SOURCE, self.today)
        self.assertEqual(history[0]["link_istituzionale"], SOURCE)
        active = archive_for_site(history, records_for_site([act], SOURCE, self.today), self.today)
        self.assertEqual(active[0]["link_istituzionale"], detailed)
        after = archive_for_site(history, [], date(2026, 12, 10))
        self.assertEqual(after[0]["link_istituzionale"], SOURCE)
        self.assertNotIn("nominativo", json.dumps(history))

    def test_old_detailed_url_is_removed_during_migration(self):
        old = [{
            "codice": "100/2026", "categoria": "Avviso", "argomento": "Attività amministrativa",
            "inizio_pubblicazione": "2026-10-01", "fine_pubblicazione": "2026-10-20",
            "link_istituzionale": "https://comune.gualtieri.me.it/albo-pretorio/tipologie/1/pubblicazioni/2-descrizione-personale",
        }]
        migrated = merge_history(old, [], SOURCE, self.today)
        self.assertEqual(migrated[0]["link_istituzionale"], SOURCE)

    def test_safe_source_and_code(self):
        self.assertEqual(safe_code("ABC-123"), "")
        self.assertEqual(safe_code("123/2026"), "123/2026")
        self.assertEqual(safe_link("https://example.org/atto", SOURCE), SOURCE)
        self.assertEqual(safe_link("javascript:alert(1)", SOURCE), SOURCE)
        self.assertEqual(category_for("Deliberazione di Giunta"), "Deliberazione")




class NewFeaturesTests(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 12, 10)
        self.source = SOURCE
        self.act = Act("999/2026", "Manutenzione impianti pubblici", "Determina", "",
                       date(2026, 12, 10), date(2026, 12, 25), SOURCE)

    def test_first_seen_is_stable_and_does_not_store_titles(self):
        from export_web import merge_history
        first = merge_history([], [self.act], SOURCE, self.today)
        self.assertIn("rilevato_il", first[0])
        self.assertNotIn("titolo", first[0])
        repeat = merge_history(first, [self.act], SOURCE, self.today)
        self.assertEqual(first[0]["rilevato_il"], repeat[0]["rilevato_il"])

    def test_monitoring_recent_feed_and_schema(self):
        from export_web import build_checks, recent_publications, parse_seen_at, load_checks
        from datetime import datetime, timezone, timedelta
        from xml.etree import ElementTree as ET
        import os
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            hist = base / "history/index.json"
            checks = base / "history/monitor.json"
            export(base / "site", SOURCE, [self.act], "ok", hist, self.today,
                   checks_path=checks)
            archive = load_history(hist)
            site_data = json.loads((base / "site/data/albo.json").read_text(encoding="utf-8"))
            self.assertEqual(len(site_data["novita"]), 1)
            self.assertEqual(site_data["monitoraggio"]["nuovi_ultimo_controllo"], 1)
            self.assertEqual(len(load_checks(checks)), 1)
            self.assertEqual(len(ET.parse(base / "site/feed.xml").getroot().findall("./channel/item")), 1)
            self.assertNotIn("Manutenzione impianti pubblici", (base / "site/feed.xml").read_text(encoding="utf-8"))
            export(base / "site", SOURCE, [self.act], "ok", hist, self.today,
                   checks_path=checks)
            twice = json.loads((base / "site/data/albo.json").read_text(encoding="utf-8"))
            self.assertEqual(twice["monitoraggio"]["nuovi_ultimo_controllo"], 0)
            self.assertEqual(len(twice["monitoraggio"]["controlli"]), 2)
            self.assertEqual(len(twice["novita"]), 1)

    def test_known_current_has_no_fake_first_seen(self):
        old = [{
            "codice": "999/2026", "categoria": "Determinazione", "argomento": "Attività amministrativa",
            "inizio_pubblicazione": "2026-12-10", "fine_pubblicazione": "2026-12-25",
            "link_istituzionale": SOURCE,
        }]
        from export_web import merge_history
        updated = merge_history(old, [self.act], SOURCE, self.today)
        self.assertNotIn("rilevato_il", updated[0])

    def test_old_archive_has_no_fake_first_seen(self):
        from export_web import merge_history
        old = [{
            "codice": "100/2026", "categoria": "Deliberazione", "argomento": "Attività amministrativa",
            "inizio_pubblicazione": "2026-11-01", "fine_pubblicazione": "2026-11-15",
            "link_istituzionale": SOURCE,
        }]
        merged = merge_history(old, [], SOURCE, self.today)
        self.assertNotIn("rilevato_il", merged[0])

if __name__ == "__main__":
    unittest.main()
