"""Due motori di bozze, entrambi opt-in; i testi non vanno mai nei log."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bozze_assistite import approved_requests, generate_local, parse_local_response, main

SOURCE = "https://comune.gualtieri.me.it/albo-pretorio/tipologie/61466/pubblicazioni/999"
TEXT = ("Un provvedimento pubblico riguarda un intervento amministrativo "
        "relativo alla manutenzione programmata di un servizio comunale.")
VALID = {
    "spiegazione": "L'atto riguarda un intervento amministrativo su un servizio pubblico.",
    "cosa_emerge": "L'estratto menziona una misura relativa alla gestione del servizio.",
    "cosa_non_si_sa": "Non risultano disponibili informazioni su esiti successivi."
}


def record(local=True):
    return {
        "codice": "101/2026",
        "inizio_pubblicazione": "2026-12-10",
        "fonte": SOURCE,
        "estratto_pubblico_approvato": TEXT,
        "revisione_privacy": True,
        "consenso_elaborazione_locale": local,
        "consenso_invio_esterno": False,
    }


class ProvidersTests(unittest.TestCase):
    def write(self, root, value):
        target = Path(root) / "istanza.json"
        target.write_text(json.dumps({"schema": 1, "documenti": [value]}), encoding="utf-8")
        return target

    def test_local_requires_own_consent_but_not_cloud_consent(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(len(approved_requests(self.write(root, record()), "ollama")), 1)
            with self.assertRaises(ValueError):
                approved_requests(self.write(root, record(False)), "ollama")
            with self.assertRaises(ValueError):
                approved_requests(self.write(root, record()), "openai")

    def test_rejects_sensitive_text_on_both(self):
        with tempfile.TemporaryDirectory() as root:
            unsafe = record()
            unsafe["estratto_pubblico_approvato"] += " Scrivere a persona@example.org."
            with self.assertRaises(ValueError):
                approved_requests(self.write(root, unsafe), "ollama")

    def test_ollama_output_strictly_validated(self):
        res = {"done": True, "message": {"content": json.dumps(VALID)}}
        self.assertEqual(parse_local_response(res), VALID)
        res["message"]["content"] = json.dumps({**VALID, "extra": "non previsto"})
        with self.assertRaises(ValueError):
            parse_local_response(res)
        res["done"] = False
        with self.assertRaises(ValueError):
            parse_local_response(res)

    def test_ollama_is_loopback_only_and_does_not_log_payload(self):
        payload = {"done": True, "message": {"content": json.dumps(VALID)}}
        with patch("bozze_assistite.http.client.HTTPConnection") as factory:
            connection = factory.return_value
            connection.getresponse.return_value.status = 200
            connection.getresponse.return_value.read.return_value = json.dumps(payload).encode()
            self.assertEqual(generate_local(record(), "modello-locale"), VALID)
            factory.assert_called_once_with("127.0.0.1", 11434, timeout=60)
            args, kw = connection.request.call_args
            self.assertEqual(args[0], "POST")
            self.assertEqual(args[1], "/api/chat")
            request = json.loads(kw["body"])
            self.assertFalse(request["stream"])
            self.assertEqual(request["format"]["type"], "object")
            self.assertIn("spiegazione", request["format"]["properties"])
            self.assertEqual(request["model"], "modello-locale")
            self.assertIn(TEXT, request["messages"][1]["content"])
            connection.close.assert_called_once()

    def test_local_fails_without_backend_and_produces_no_draft(self):
        with tempfile.TemporaryDirectory() as root:
            req = self.write(root, record())
            with patch("sys.argv", ["bozze_assistite", "--input", str(req),
                                    "--motore", "ollama", "--invia"]), \
                 patch.dict(os.environ, {"ALBO_ANALISI_LOCALE": "", "OLLAMA_MODEL": "test"}), \
                 patch("bozze_assistite.generate_local") as gen:
                with self.assertRaises(SystemExit):
                    main()
                gen.assert_not_called()
            self.assertFalse((Path(root) / "analisi.json").exists())

    def test_dry_runs_are_network_free(self):
        with tempfile.TemporaryDirectory() as root:
            req = self.write(root, record())
            with patch("sys.argv", ["bozze_assistite", "--input", str(req),
                                    "--motore", "ollama"]), \
                 patch("bozze_assistite.generate_local") as local:
                self.assertEqual(main(), 0)
                local.assert_not_called()

    def test_local_generates_unapproved_draft_only(self):
        with tempfile.TemporaryDirectory() as root:
            req = self.write(root, record())
            out = Path(root) / "bozze" / "risultato.json"
            with patch("sys.argv", ["bozze_assistite", "--input", str(req),
                                    "--output", str(out), "--motore", "ollama", "--invia"]), \
                 patch.dict(os.environ, {"ALBO_ANALISI_LOCALE": "abilitata",
                                         "OLLAMA_MODEL": "test"}), \
                 patch("bozze_assistite.generate_local", return_value=VALID):
                self.assertEqual(main(), 0)
            saved = json.loads(out.read_text(encoding="utf-8"))["schede"][0]
            self.assertEqual(saved["stato"], "bozza")
            self.assertIs(saved["verifica_documentale"], False)
            self.assertEqual(saved["spiegazione"], VALID["spiegazione"])


if __name__ == "__main__":
    unittest.main()
