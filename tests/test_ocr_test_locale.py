"""Verifica in memoria del percorso locale per l'OCR del documento."""
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfWriter
from ocr_test_locale import local_ocr


class LocalOcrTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        pdf = self.root / "input_privati" / "allegati" / "campione.pdf"
        pdf.parent.mkdir(parents=True)
        writer = PdfWriter()
        writer.add_blank_page(width=400, height=400)
        out = BytesIO()
        writer.write(out)
        pdf.write_bytes(out.getvalue())

    def test_requires_explicit_review_consent(self):
        with patch("ocr_test_locale.recognize_page") as rec:
            with self.assertRaises(ValueError):
                local_ocr(self.root, "input_privati/allegati/campione.pdf", 1, False)
            rec.assert_not_called()

    def test_writes_only_private_file_and_not_stdout(self):
        with patch("ocr_test_locale.render_page", return_value=b"PNG"), patch(
            "ocr_test_locale.recognize_page", return_value="Testo di prova riservato"
        ) as rec:
            path = local_ocr(self.root, "input_privati/allegati/campione.pdf", 1, True)
            self.assertEqual(path.read_text(encoding="utf-8"), "Testo di prova riservato")
            self.assertIn("input_privati/ocr_pagine", path.as_posix())
            self.assertEqual(rec.call_count, 1)
            with self.assertRaises(FileExistsError):
                local_ocr(self.root, "input_privati/allegati/campione.pdf", 1, True)

    def test_missing_or_external_pdf_rejected(self):
        for path in ("../segreto.pdf", "https://example.org/campione.pdf",
                     "site/data/albo.json"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                local_ocr(self.root, path, 1, True)

    def test_reject_invalid_page_numbers(self):
        for n in (0, 4, True, -1):
            with self.subTest(n=n), self.assertRaises(ValueError):
                local_ocr(self.root, "input_privati/allegati/campione.pdf", n, True)

    def test_empty_ocr_is_rejected(self):
        with patch("ocr_test_locale.render_page", return_value=b"PNG"), patch(
            "ocr_test_locale.recognize_page", return_value=" \n "
        ):
            with self.assertRaises(ValueError):
                local_ocr(self.root, "input_privati/allegati/campione.pdf", 1, True)


if __name__ == "__main__":
    unittest.main()
