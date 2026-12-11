"""Il modulo linguistico deve restare inattivo senza doppia autorizzazione."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from bozze_assistite import approved_requests, parse_response, main


SOURCE="https://comune.gualtieri.me.it/albo-pretorio/tipologie/61466/pubblicazioni/999"
TEXT="L'atto riguarda un intervento amministrativo pubblico relativo al servizio comunale di pulizia."


class DraftTests(unittest.TestCase):
    def record(self):
        return {"codice":"101/2026","inizio_pubblicazione":"2026-12-10",
                "fonte":SOURCE,"estratto_pubblico_approvato":TEXT,
                "revisione_privacy":True,"consenso_invio_esterno":True}

    def write(self,root,record):
        path=Path(root)/"richiesta.json"
        path.write_text(json.dumps({"schema":1,"documenti":[record]}),encoding="utf-8")
        return path

    def test_requires_privacy_and_consent(self):
        with tempfile.TemporaryDirectory() as d:
            r=self.record()
            r["revisione_privacy"]=False
            with self.assertRaises(ValueError):approved_requests(self.write(d,r))

    def test_rejects_email(self):
        with tempfile.TemporaryDirectory() as d:
            r=self.record()
            r["estratto_pubblico_approvato"]=TEXT+" Per informazioni contattare privato@example.org."
            with self.assertRaises(ValueError):approved_requests(self.write(d,r))

    def test_local_dry_run_never_calls_api(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.write(d,self.record())
            with patch("sys.argv",["bozze_assistite","--input",str(p)]), \
                 patch("bozze_assistite.generate") as external:
                self.assertEqual(main(),0)
                external.assert_not_called()

    def test_schema_validation(self):
        content={"spiegazione":"Si descrive un'attività amministrativa sul territorio comunale.",
                 "cosa_emerge":"L'estratto menziona una decisione sulla gestione di un servizio pubblico.",
                 "cosa_non_si_sa":"Non si conoscono eventuali risultati o provvedimenti successivi."}
        response={"status":"completed","output":[{"content":[{"type":"output_text","text":json.dumps(content)}]}]}
        self.assertEqual(parse_response(response),content)
        content["cosa_emerge"]="Scrivi a privato@example.org per altre informazioni."
        response["output"][0]["content"][0]["text"]=json.dumps(content)
        with self.assertRaises(ValueError):parse_response(response)


if __name__=="__main__":
    unittest.main()
