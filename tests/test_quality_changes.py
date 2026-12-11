"""Test senza rete: classificazione, integrità, snapshot e variazioni."""
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from albo_monitor.models import Act
from export_web import (
    SOURCE, category_for, detect_changes, export, load_changes, load_snapshot,
    quality_summary, snapshot_records,
)


NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
TODAY = date(2026, 12, 11)


def row(code, end="2026-12-25", kind="Determinazione"):
    return {"codice": code, "inizio_pubblicazione": "2026-12-11",
            "fine_pubblicazione": end, "categoria": kind}


class CategoryQualityTests(unittest.TestCase):
    def test_explicit_category_and_safe_fallback(self):
        self.assertEqual(category_for("ATTO AMMINISTRATIVO", "DETERMINA A CONTRARRE"), "Determinazione")
        self.assertEqual(category_for("", "Deliberazione di giunta comunale"), "Deliberazione")
        self.assertEqual(category_for("", "ORDINANZA N. 23"), "Ordinanza")
        self.assertEqual(category_for("", "DECRETO DEL SINDACO"), "Decreto")
        self.assertEqual(category_for("", "Avviso pubblico selezione"), "Avviso")
        self.assertEqual(category_for("", "BANDO PUBBLICO"), "Bando o gara")
        self.assertEqual(category_for("", "Lavori effettuati con determina precedente"), "Atto amministrativo")


    def test_official_plural_typologies_from_municipal_albo(self):
        # Diciture attestate nella colonna Tipologia dell'Albo di Gualtieri Sicamino'.
        cases = {
            "Determine Dirigenziali": "Determinazione",
            "Determine Sindacali": "Determinazione",
            "Delibere di Giunta Municipale": "Deliberazione",
            "Deliberazioni OSL": "Deliberazione",
            "Deliberazioni di Giunta dell'Unione dei Comuni": "Deliberazione",
            "Ordinanze Sindacali": "Ordinanza",
            "Avviso pubblico": "Avviso",
            "Avviso Deposito Atti": "Avviso",
            "Avviso di Gara": "Bando o gara",
        }
        for official, expected in cases.items():
            with self.subTest(official=official):
                self.assertEqual(category_for(official, "Approvazione progetto comunale"), expected)

    def test_official_typology_overrides_inconsistent_title(self):
        # Il titolo puo' citare atti diversi dal provvedimento pubblicato.
        self.assertEqual(category_for("Delibere di Giunta Municipale",
                                      "Avviso pubblico - approvazione protocollo"), "Deliberazione")
        self.assertEqual(category_for("Determine Dirigenziali",
                                      "Presa d'atto della deliberazione precedente"), "Determinazione")
        self.assertEqual(category_for("Avviso pubblico",
                                      "Elenco delle determinazioni comunali"), "Avviso")
        self.assertEqual(category_for("Ordinanze Sindacali",
                                      "Chiusura temporanea della circolazione"), "Ordinanza")

    def test_unknown_typology_not_guessed_from_context(self):
        self.assertEqual(category_for("Elettorale", "Risultati operazioni elettorali"),
                         "Atto amministrativo")
        self.assertEqual(category_for("Atto amministrativo",
                                      "Lavori effettuati con determina precedente"),
                         "Atto amministrativo")
        self.assertEqual(category_for("Generico", "Affidamento di beni pubblici"),
                         "Atto amministrativo")
        self.assertEqual(category_for("Avviso pubblico", "Deliberazione n. 12"),
                         "Avviso")

    def test_official_typology_in_realistic_listing(self):
        from albo_monitor.scraper import parse_listing_html
        from export_web import records_for_site, SOURCE
        from datetime import date
        html = """
        <table><thead><tr><th>Repertorio</th><th>Titolo</th><th>Tipologia</th>
        <th>Richiedente</th><th>Inizio</th><th>Fine</th></tr></thead><tbody>
        <tr><td>2026002001</td><td>Manutenzione impianti</td><td>Determine Dirigenziali</td>
        <td>Ufficio tecnico</td><td>11/12/2026</td><td>26/12/2026</td></tr>
        <tr><td>2026002002</td><td>Approvazione bilancio</td><td>Delibere di Giunta Municipale</td>
        <td>Ufficio finanziario</td><td>11/12/2026</td><td>26/12/2026</td></tr>
        <tr><td>2026002003</td><td>Chiusura stradale</td><td>Ordinanze Sindacali</td>
        <td>Sindaco</td><td>11/12/2026</td><td>26/12/2026</td></tr>
        </tbody></table>
        """
        acts = parse_listing_html(html, SOURCE)
        result = records_for_site(acts, SOURCE, date(2026, 12, 11))
        self.assertEqual({x["codice"]: x["categoria"] for x in result},
                         {"2026002001": "Determinazione",
                          "2026002002": "Deliberazione",
                          "2026002003": "Ordinanza"})

    def test_no_events_on_initial_snapshot(self):
        self.assertEqual(detect_changes([], [row("100")], TODAY, NOW, False), [])

    def test_changes_are_metadata_only(self):
        old = [row("100", kind="Avviso"), row("101"), row("102")]
        new = [row("100", end="2026-12-27", kind="Determinazione"), row("103")]
        events = detect_changes(old, new, TODAY, NOW, True)
        kinds = [e["evento"] for e in events]
        self.assertEqual(kinds.count("nuovo"), 1)
        self.assertEqual(kinds.count("scadenza_modificata"), 1)
        self.assertEqual(kinds.count("categoria_modificata"), 1)
        self.assertEqual(kinds.count("non_rilevato_prima_scadenza"), 2)
        self.assertTrue(all("titolo" not in e and "link_istituzionale" not in e for e in events))

    def test_expired_disappearance_not_an_anomaly(self):
        old = [row("100", end="2026-12-09")]
        self.assertFalse(detect_changes(old, [], TODAY, NOW, True))

    def test_snapshot_file_and_category_preserve(self):
        act = Act("999/2026", "DETERMINA manutenzione strade", "Generico",
                  "", date(2026, 12, 10), date(2026, 12, 25), SOURCE)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "site"
            h = root / "history/index.json"
            checks = root / "history/monitor.json"
            snap = root / "history/snapshot.json"
            changes = root / "history/changes.json"
            diag = {"pagine_lette": 3, "righe_esaminate": 12,
                    "record_unici": 12, "paginazione_completa": True}
            export(out, SOURCE, [act], "ok", h, TODAY, checks_path=checks,
                   snapshot_path=snap, changes_path=changes, diagnostics=diag)
            initialized, saved = load_snapshot(snap)
            self.assertTrue(initialized)
            self.assertEqual(len(saved), 1)
            self.assertFalse(load_changes(changes))
            self.assertNotIn("titolo", snap.read_text(encoding="utf-8"))
            self.assertEqual(saved[0]["categoria"], "Determinazione")
            act2 = Act("1000/2026", "AVVISO pubblico", "Generico", "",
                       date(2026, 12, 11), date(2026, 12, 25), SOURCE)
            export(out, SOURCE, [act, act2], "ok", h, TODAY, checks_path=checks,
                   snapshot_path=snap, changes_path=changes, diagnostics=diag)
            self.assertEqual(load_changes(changes)[0]["evento"], "nuovo")
            self.assertEqual(load_changes(changes)[0]["codice"], "1000/2026")

    def test_aggregate_quality(self):
        acts = [Act("1", "Atto", "Generico", "", date(2026,12,11), date(2026,12,25), SOURCE)]
        q = quality_summary(acts, [], {"pagine_lette": 2, "paginazione_completa": True}, [])
        self.assertTrue(q["paginazione_completa"])
        self.assertEqual(q["pagine_lette"], 2)


if __name__ == "__main__":
    unittest.main()
