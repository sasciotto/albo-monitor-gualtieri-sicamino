"""Verifica offline degli indicatori OCR senza documenti istituzionali."""
import unittest
from unittest.mock import patch, Mock

from qualita_ocr import words, edit_distance, accuracy, tsv_indicators, benchmark


class AccuracyTests(unittest.TestCase):
    def test_normalization_and_character_error(self):
        self.assertEqual(words("L'ATTO, n. 12!"), ["l", "atto", "n", "12"])
        report = accuracy("Delibera adottata", "Delibera adottata")
        self.assertEqual(report["cer"], 0)
        self.assertEqual(report["wer"], 0)
        self.assertEqual(report["pagina"], 1)

    def test_wrong_text_gives_real_errors(self):
        report = accuracy("approvazione progetto", "approvazione bando")
        self.assertGreater(report["cer"], 0)
        self.assertEqual(report["wer"], 0.5)

    def test_inserted_tokens_and_accents(self):
        report = accuracy("L'atto è approvato", "L atto è stato approvato")
        self.assertEqual(report["wer"], 0.25)

    def test_bounded_and_invalid_reference(self):
        with self.assertRaises(ValueError):
            accuracy("", "testo")
        with self.assertRaises(ValueError):
            accuracy("t" * 3501, "")
        with self.assertRaises(ValueError):
            tsv_indicators(b"arbitrary unstructured text")

    def test_edit_distance_order_independent(self):
        self.assertEqual(edit_distance("abc", "ab"), 1)
        self.assertEqual(edit_distance("ab", "abc"), 1)
        self.assertEqual(edit_distance(["a", "b"], ["a", "c"]), 1)

    def test_tsv_statistics_do_not_leak_content(self):
        tsv = (b"level\tconf\ttext\n"
               b"1\t-1\t\n"
               b"5\t95\tCONTENUTO-RISERVATO\n"
               b"5\t77\tTESTO-COMUNALE\n"
               b"5\t-1\tSCARTATO\n")
        report = tsv_indicators(tsv)
        self.assertEqual(report, {"parole_riconosciute": 2,
                                  "confidenza_media_indicativa": 86.0})
        self.assertNotIn("RISERVATO", str(report))
        self.assertEqual(tsv_indicators(b"level\tconf\ttext\n")["parole_riconosciute"], 0)

    def test_benchmark_uses_only_synthetic_reference(self):
        sample = b"COMUNE DI PROVA - UFFICIO TECNICO\nDETERMINAZIONE NUMERO 42 DEL 2026\n" \
                 b"Oggetto: manutenzione ordinaria dell illuminazione pubblica.\n" \
                 b"Il responsabile approva la relazione tecnica del progetto.\n" \
                 b"La procedura prevede una fase di verifica documentale.\n" \
                 b"Il provvedimento e pubblicato all albo per quindici giorni."
        with patch("qualita_ocr.subprocess.run", return_value=Mock(returncode=0, stdout=sample)) as run:
            report = benchmark()
            self.assertEqual(report["cer"], 0)
            self.assertEqual(report["wer"], 0)
            self.assertEqual(run.call_args.kwargs["stderr"], __import__("subprocess").DEVNULL)


if __name__ == "__main__":
    unittest.main()
