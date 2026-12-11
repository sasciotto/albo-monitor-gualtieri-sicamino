"""Test senza rete del pilota PDF: link, formati e limiti."""
import unittest
from io import BytesIO
from unittest.mock import Mock, patch
from pypdf import PdfWriter
from verifica_pdf import approved_https, classify_pdf, pdf_links, get_bounded

SOURCE = "https://comune.gualtieri.me.it/albo-pretorio/tipologie/1/pubblicazioni/2-demo"
STORAGE = "https://mycity.s3.sbg.io.cloud.ovh.net/4917230/DD_733_2026.pdf"


class PdfPilotTests(unittest.TestCase):
    def test_strict_hosts(self):
        self.assertTrue(approved_https(SOURCE))
        self.assertTrue(approved_https(STORAGE))
        for url in ("http://comune.gualtieri.me.it/a.pdf", "https://evil.org/a.pdf",
                    "https://comune.gualtieri.me.it.evil.org/a.pdf",
                    "https://user:pass@comune.gualtieri.me.it/a.pdf",
                    "https://comune.gualtieri.me.it:444/a.pdf", "file:///etc/passwd"):
            with self.subTest(url=url):
                self.assertFalse(approved_https(url))

    def test_links_and_dedup(self):
        html = ('<a href="'+STORAGE+'">DD_733_2026.pdf</a>'
                '<a href="'+STORAGE+'">Ripetuto.pdf</a>'
                '<a href="/allegato/visualizza">Documento.pdf</a>'
                '<a href="https://evil.org/f.pdf">Falso.pdf</a>')
        self.assertEqual(pdf_links(html, SOURCE),
            [STORAGE, "https://comune.gualtieri.me.it/allegato/visualizza"])
        self.assertEqual(pdf_links(html, "https://evil.org/"), [])

    def test_blank_pdf_not_textual(self):
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        buffer = BytesIO()
        writer.write(buffer)
        self.assertEqual(classify_pdf(buffer.getvalue()), "testo_scarso_o_scansione")
        self.assertEqual(classify_pdf(b"non pdf"), "formato_non_pdf")

    def test_readable_and_encrypted(self):
        with patch("verifica_pdf.PdfReader") as factory:
            reader = factory.return_value
            reader.is_encrypted = False
            reader.pages = [Mock(extract_text=lambda: "Testo amministrativo. " * 20)]
            self.assertEqual(classify_pdf(b"%PDF-prova"), "testo_leggibile")
            reader.is_encrypted = True
            self.assertEqual(classify_pdf(b"%PDF-prova"), "protetto")

    def test_large_file_prevented(self):
        response = Mock(status_code=200, headers={"content-length":"9000000"})
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        session = Mock()
        session.get.return_value = response
        body, status = get_bounded(session, STORAGE, 8_000_000)
        self.assertIsNone(body)
        self.assertEqual(status, "troppo_grande")
        self.assertFalse(session.get.call_args.kwargs["allow_redirects"])

    def test_redirect_is_not_followed(self):
        response = Mock(status_code=302, headers={})
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        session = Mock()
        session.get.return_value = response
        body, status = get_bounded(session, SOURCE, 1_000_000, html=True)
        self.assertIsNone(body)
        self.assertEqual(status, "non_disponibile")


if __name__ == "__main__":
    unittest.main()
