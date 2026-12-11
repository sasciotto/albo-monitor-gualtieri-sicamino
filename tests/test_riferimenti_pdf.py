"""Test senza rete del tracciamento di pagine e controllo dei riferimenti."""
import json
from io import BytesIO
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter
from riferimenti_pdf import prepare, example, official_detail, safe_pdf

TODAY = __import__("datetime").date(2026, 12, 11)


def write_pdf(root: Path, pages=2):
    target = root / "input_privati" / "allegati" / "documento.pdf"
    target.parent.mkdir(parents=True, exist_ok=True)
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=400, height=400)
    out = BytesIO()
    writer.write(out)
    target.write_bytes(out.getvalue())


def reviewed():
    data = example()
    record = data["documenti"][0]
    record["privacy_verificata"] = True
    record["pagine"][0]["verificata_visivamente"] = True
    return data


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        write_pdf(self.root)

    def test_only_local_page_references_are_prepared(self):
        report = prepare(reviewed(), self.root, TODAY)
        one = report["schede"][0]
        self.assertEqual(one["riferimenti"], ["PDF pagina 1 - dispositivo"])
        self.assertEqual(one["pagine_documento"], 2)
        self.assertEqual(len(one["impronta_pdf_sha256"]), 64)
        self.assertEqual(one["stato"], "bozza_da_approvare")
        self.assertFalse(one["verifica_testuale_automatica"])
        self.assertNotIn("file_locale", json.dumps(report))
        self.assertNotIn("documento.pdf", json.dumps(report))

    def test_missing_manual_review_is_rejected(self):
        payload = reviewed()
        payload["documenti"][0]["privacy_verificata"] = False
        with self.assertRaises(ValueError):
            prepare(payload, self.root, TODAY)
        payload = reviewed()
        payload["documenti"][0]["pagine"][0]["verificata_visivamente"] = False
        with self.assertRaises(ValueError):
            prepare(payload, self.root, TODAY)

    def test_out_of_bounds_page_is_rejected(self):
        for number in (0, 3, -1, True):
            payload = reviewed()
            payload["documenti"][0]["pagine"][0]["pagina"] = number
            with self.subTest(number=number), self.assertRaises(ValueError):
                prepare(payload, self.root, TODAY)

    def test_unapproved_excerpt_field_is_rejected(self):
        payload = reviewed()
        payload["documenti"][0]["estratto_ocr"] = "Dati riservati"
        with self.assertRaises(ValueError):
            prepare(payload, self.root, TODAY)

    def test_private_path_only_and_no_traversal(self):
        for path in ("../README.md", "site/data/albo.json",
                     "input_privati/../../segreti.pdf"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    safe_pdf(self.root, path)

    def test_official_source_only(self):
        self.assertTrue(official_detail(reviewed()["documenti"][0]["fonte"]))
        for url in ("https://attacker.example/file", "http://comune.gualtieri.me.it/albo-pretorio/a",
                    "https://comune.gualtieri.me.it.evil.org/albo-pretorio/",
                    "https://comune.gualtieri.me.it/altro"):
            self.assertFalse(official_detail(url))

    def test_duplicate_reference_not_accepted(self):
        payload = reviewed()
        payload["documenti"][0]["pagine"].append(payload["documenti"][0]["pagine"][0].copy())
        with self.assertRaises(ValueError):
            prepare(payload, self.root, TODAY)

    def test_multiple_pages_have_distinct_citations(self):
        payload = reviewed()
        payload["documenti"][0]["pagine"].append({
            "pagina": 2, "sezione": "premesse", "verificata_visivamente": True})
        report = prepare(payload, self.root, TODAY)
        self.assertEqual(report["schede"][0]["riferimenti"],
                         ["PDF pagina 1 - dispositivo", "PDF pagina 2 - premesse"])

    def test_future_review_date_is_rejected(self):
        payload = reviewed()
        payload["documenti"][0]["verificato_il"] = "2026-12-12"
        with self.assertRaises(ValueError):
            prepare(payload, self.root, TODAY)


if __name__ == "__main__":
    unittest.main()
