"""Verifica offline dell'allineamento OCR con trascrizione manuale."""
import json
from datetime import date
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory

from pypdf import PdfWriter
from confronto_ocr_privato import compare, example, render_page, safe_reference

TODAY = date(2026, 12, 11)
REFERENCE = ("Comune di Prova Ufficio Tecnico. "
             "La relazione del progetto e stata approvata. "
             "La verifica riguarda la procedura amministrativa e la documentazione pubblica. ") * 4


class PrivateReviewTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        pdf = self.root / "input_privati" / "allegati" / "campione.pdf"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        writer = PdfWriter()
        writer.add_blank_page(width=400, height=400)
        out = BytesIO()
        writer.write(out)
        pdf.write_bytes(out.getvalue())
        ref = self.root / "input_privati" / "trascrizioni" / "pagina_1.txt"
        ref.parent.mkdir(parents=True, exist_ok=True)
        ref.write_text(REFERENCE, encoding="utf-8")

    def reviewed(self):
        manifest = example()
        manifest["documenti"][0]["privacy_verificata"] = True
        manifest["documenti"][0]["verificata_visivamente"] = True
        return manifest

    def test_exact_transcription_has_zero_errors_and_is_not_published(self):
        with patch("confronto_ocr_privato.recognize_page", return_value=REFERENCE):
            report = compare(self.reviewed(), self.root, TODAY)
        result = report["riscontri"][0]
        self.assertEqual(result["cer"], 0)
        self.assertEqual(result["wer"], 0)
        self.assertEqual(result["riscontro_ocr"], "allineamento_campione")
        self.assertFalse(result["pubblicazione_autorizzata"])
        self.assertEqual(result["stato"], "bozza_privata_non_approvata")
        self.assertNotIn(REFERENCE, json.dumps(report))
        self.assertNotIn("file_locale", json.dumps(report))

    def test_wrong_recognition_requires_review(self):
        with patch("confronto_ocr_privato.recognize_page", return_value="Testo di altro documento"):
            result = compare(self.reviewed(), self.root, TODAY)["riscontri"][0]
        self.assertEqual(result["riscontro_ocr"], "da_ricontrollare")
        self.assertGreater(result["wer"], 0.20)

    def test_missing_manual_attestation_fails(self):
        for field in ("privacy_verificata", "verificata_visivamente"):
            manifest = self.reviewed()
            manifest["documenti"][0][field] = False
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare(manifest, self.root, TODAY)

    def test_wrong_page_fails_before_ocr(self):
        for value in (0, 2, True, 4):
            manifest = self.reviewed()
            manifest["documenti"][0]["pagina"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                compare(manifest, self.root, TODAY)

    def test_private_reference_path_restrictions(self):
        for value in ("../outside.txt", "site/data/albo.json", "input_privati/../../secret.txt"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                safe_reference(self.root, value)

    def test_added_ocr_text_is_rejected(self):
        manifest = self.reviewed()
        manifest["documenti"][0]["trascrizione_ocr"] = "Dati sensibili"
        with self.assertRaises(ValueError):
            compare(manifest, self.root, TODAY)

    def test_render_first_page_png_only(self):
        data = (self.root / "input_privati" / "allegati" / "campione.pdf").read_bytes()
        png = render_page(data, 1)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_short_reference_fails(self):
        target = self.root / "input_privati" / "trascrizioni" / "pagina_1.txt"
        target.write_text("Poche parole", encoding="utf-8")
        with self.assertRaises(ValueError):
            safe_reference(self.root, "input_privati/trascrizioni/pagina_1.txt")

    def test_no_real_document_validation_in_test_fixtures(self):
        self.assertIn("Comune di Prova", REFERENCE)
        self.assertFalse(self.reviewed()["documenti"][0].get("pubblicazione_autorizzata", False))
