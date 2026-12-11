"""Analisi di CUP/CIG, minimizzazione e approvazione esplicita: nessuna rete."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from analisi_amministrativa import (
    identifying_codes, phase_hint, link_procedures, approved_interpretations,
)

TODAY = date(2026, 12, 11)
SOURCE = "https://comune.gualtieri.me.it/albo-pretorio/tipologie/61466/pubblicazioni/999"


def act(code, title, end="2026-12-26"):
    return {"codice": code, "titolo": title, "categoria": "Determinazione",
            "inizio_pubblicazione": "2026-12-10", "fine_pubblicazione": end,
            "data_emissione": "2026-12-09", "link_istituzionale": SOURCE}


class AnalysisTests(unittest.TestCase):
    def test_only_explicit_real_identifiers(self):
        codes = identifying_codes("Progetto CUP A12B345C678D901, affidamento CIG B123456789")
        self.assertEqual(codes, {"CUP:A12B345C678D901", "CIG:B123456789"})
        self.assertEqual(identifying_codes("Intervento su CUP non disponibile"), set())

    def test_evidence_not_assumed_from_title(self):
        self.assertIn("richiamato", phase_hint("Affidamento di lavori"))
        self.assertIn("non determinabile", phase_hint("Attività ordinaria"))

    def test_group_only_with_shared_identifier(self):
        rows = [
            act("101/2026", "Progetto CUP A12B345C678D901"),
            act("102/2026", "Affidamento CUP A12B345C678D901"),
            act("103/2026", "Progetto CUP Z12B345C678D901"),
            act("104/2026", "Atto privato nominativo", "2026-11-30"),
        ]
        groups = link_procedures(rows, TODAY)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["n_riferimenti"], 2)
        self.assertTrue(all("titolo" not in x for x in groups[0]["atti"]))
        self.assertTrue(all("link_istituzionale" not in x for x in groups[0]["atti"]))

    def test_unapproved_or_expired_not_published(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "cards.json"
            payload = {"schema": 1, "schede": [
                {"codice": "101/2026", "inizio_pubblicazione": "2026-12-10", "stato": "bozza"},
            ]}
            path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(approved_interpretations(path, [act("101/2026", "Test")], TODAY), [])

    def test_approved_card_requires_source_review_and_public_text(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "cards.json"
            record = {
                "codice": "101/2026", "inizio_pubblicazione": "2026-12-10",
                "fonte": SOURCE, "stato": "approvato",
                "verifica_documentale": True, "approvato_il": "2026-12-11",
                "revisione": {"revisore_id": "redazione-01", "verificato_il": "2026-12-11",
                             "privacy_verificata": True},
                "riferimenti": ["Pagina 2 - dispositivo, paragrafo 1"],
                "spiegazione": "L'atto riguarda un procedimento amministrativo descritto nella fonte.",
                "cosa_emerge": "Il testo indica il passaggio descritto nel provvedimento pubblico.",
                "cosa_non_si_sa": "La documentazione consultata non permette di confermare gli sviluppi successivi.",
            }
            path.write_text(json.dumps({"schema":1,"schede":[record]}), encoding="utf-8")
            good = approved_interpretations(path, [act("101/2026", "Procedura")], TODAY)
            self.assertEqual(len(good), 1)
            self.assertEqual(good[0]["metodo"], "sintesi_documentale_revisionata")
            self.assertEqual(good[0]["riferimenti"], ["Pagina 2 - dispositivo, paragrafo 1"])
            self.assertNotIn("revisore_id", good[0])
            del record["revisione"]
            path.write_text(json.dumps({"schema":1,"schede":[record]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                approved_interpretations(path, [act("101/2026", "Procedura")], TODAY)
            record["revisione"] = {"revisore_id": "redazione-01", "verificato_il": "2026-12-11",
                                  "privacy_verificata": True}
            record["riferimenti"] = []
            path.write_text(json.dumps({"schema":1,"schede":[record]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                approved_interpretations(path, [act("101/2026", "Procedura")], TODAY)
            record["riferimenti"] = ["Pagina 2 - dispositivo, paragrafo 1"]
            record["cosa_emerge"] = "Scrivi a persona@example.org per info sulla procedura"
            path.write_text(json.dumps({"schema":1,"schede":[record]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                approved_interpretations(path, [act("101/2026", "Procedura")], TODAY)

    def test_no_persistence_of_titles_in_approved_payload(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "cards.json"
            path.write_text('{"schema":1,"schede":[]}', encoding="utf-8")
            self.assertEqual(approved_interpretations(path, [], TODAY), [])


if __name__ == "__main__":
    unittest.main()
