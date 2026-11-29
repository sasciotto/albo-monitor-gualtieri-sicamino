"""Test dell'indice pubblico, senza accesso alla rete."""
import unittest
from datetime import date
from albo_monitor.models import Act
from export_web import records_for_site, safe_code, safe_link

SOURCE = "https://comune.gualtieri.me.it/albo-pretorio"

class IndexTests(unittest.TestCase):
    def test_fail_closed_and_approval(self):
        today = date(2026, 11, 29)
        acts = [
            Act("123/2026","Manutenzione delle strade","Determina","",date(2026,11,25),date(2026,12,5),"https://comune.gualtieri.me.it/atto/123"),
            Act("124/2026","Pubblicazione di matrimonio","Avviso","",date(2026,11,25),date(2026,12,5),"https://comune.gualtieri.me.it/atto/124"),
            Act("125/2026","Scaduto","Delibera","",date(2026,11,1),date(2026,11,10),"https://comune.gualtieri.me.it/atto/125"),
        ]
        result = records_for_site(acts,SOURCE,{},today)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["titolo"],"Pubblicazione amministrativa")
        result = records_for_site(acts,SOURCE,{"123/2026":"Manutenzione delle strade"},today)
        self.assertEqual(result[0]["titolo"],"Manutenzione delle strade")
        self.assertEqual(set(result[0]),{"titolo","codice","link_istituzionale"})

    def test_non_numeric_code_rejected(self):
        self.assertEqual(safe_code("ABC-123"),"")
        self.assertEqual(safe_code("2026001256"),"2026001256")

    def test_external_link_rejected(self):
        self.assertEqual(safe_link("https://example.org/atto",SOURCE),SOURCE)
        self.assertEqual(safe_link("javascript:alert(1)",SOURCE),SOURCE)

if __name__=="__main__":
    unittest.main()
