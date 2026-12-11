"""Test senza rete del singolo tentativo OCR locale."""
from io import BytesIO
from unittest import TestCase
from unittest.mock import Mock, patch

from pypdf import PdfWriter
from ocr_pilota import render_first_page, recognize_png, probe_pdf


class OcrPilotTests(TestCase):
    def test_empty_input_is_rejected(self):
        self.assertIsNone(render_first_page(b"not a PDF"))
        self.assertEqual(recognize_png(b""), "ocr_non_disponibile")

    def test_genuine_blank_pdf_can_be_rendered_in_memory(self):
        writer = PdfWriter()
        writer.add_blank_page(width=250, height=350)
        output = BytesIO()
        writer.write(output)
        image = render_first_page(output.getvalue())
        self.assertIsInstance(image, bytes)
        self.assertTrue(image.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_image_pdf_stays_inside_pixel_limit(self):
        writer = PdfWriter()
        writer.add_blank_page(width=4000, height=4000)
        output = BytesIO()
        writer.write(output)
        self.assertIsNone(render_first_page(output.getvalue()))

    def test_ocr_text_is_counted_not_returned(self):
        secret = "dato-personale-non-stampare-" * 12
        with patch("ocr_pilota.subprocess.run") as call:
            call.return_value = Mock(returncode=0, stdout=secret.encode())
            status = recognize_png(b"\x89PNG......")
            self.assertEqual(status, "ocr_testo_rilevato")
            self.assertNotIn(secret, status)
            self.assertEqual(call.call_args.kwargs["stderr"], __import__("subprocess").DEVNULL)
            self.assertEqual(call.call_args.kwargs["input"], b"\x89PNG......")

    def test_ocr_inadequate_or_error(self):
        with patch("ocr_pilota.subprocess.run") as call:
            call.return_value = Mock(returncode=0, stdout=b"few")
            self.assertEqual(recognize_png(b"PNG"), "ocr_testo_insufficiente")
            call.return_value = Mock(returncode=1, stdout=b"secret")
            self.assertEqual(recognize_png(b"PNG"), "ocr_non_disponibile")

    def test_skip_ocr_for_existing_text_and_invalid_pdf(self):
        with patch("ocr_pilota.classify_pdf", return_value="testo_leggibile"), patch(
            "ocr_pilota.render_first_page"
        ) as render:
            self.assertEqual(probe_pdf(b"%PDF-..."), "ocr_non_necessario")
            render.assert_not_called()
        with patch("ocr_pilota.classify_pdf", return_value="protetto"), patch(
            "ocr_pilota.render_first_page"
        ) as render:
            self.assertEqual(probe_pdf(b"%PDF-..."), "pdf_non_idoneo")
            render.assert_not_called()

    def test_render_failure_cannot_trigger_ocr(self):
        with patch("ocr_pilota.classify_pdf", return_value="testo_scarso_o_scansione"), patch(
            "ocr_pilota.render_first_page", return_value=None
        ), patch("ocr_pilota.recognize_png") as recognize:
            self.assertEqual(probe_pdf(b"%PDF-..."), "render_non_disponibile")
            recognize.assert_not_called()

    def test_only_aggregate_indicative_confidence(self):
        from ocr_pilota import indicative_confidence
        sensitive_word = "NOMINATIVO-DA-NON-STAMPARE"
        tsv = ("level\\tconf\\ttext\\n5\\t93\\t" + sensitive_word + "\\n").encode()
        # TSV di prova: i token non devono essere propagati nei risultati.
        tsv = tsv.replace(b"\\t", b"\t").replace(b"\\n", b"\n")
        with patch("ocr_pilota.subprocess.run") as process:
            process.return_value = Mock(returncode=0, stdout=tsv)
            result = indicative_confidence(b"PNG-fittizio")
            self.assertEqual(result["parole_riconosciute"], 1)
            self.assertEqual(result["confidenza_media_indicativa"], 93.0)
            self.assertNotIn(sensitive_word, repr(result))
            self.assertEqual(process.call_args.kwargs["stderr"], __import__("subprocess").DEVNULL)

    def test_ocr_timeout_is_handled_without_leaks(self):
        import subprocess
        with patch("ocr_pilota.subprocess.run", side_effect=subprocess.TimeoutExpired("tesseract", 25)):
            self.assertEqual(recognize_png(b"PNG"), "ocr_non_disponibile")
