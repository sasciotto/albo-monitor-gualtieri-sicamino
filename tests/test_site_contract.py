"""Verifica contratti essenziali di HTML/JavaScript e accessibilità."""
import re
import unittest
from pathlib import Path

SITE = Path("site")


class SiteContractTests(unittest.TestCase):
    def test_dom_ids_and_dynamic_selectors(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        js = (SITE / "assets/app.js").read_text(encoding="utf-8")
        ids = re.findall(r'\bid="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)), "ID duplicati nella pagina")
        used_ids = set(re.findall(r'el\("([^"]+)"\)', js))
        self.assertFalse(used_ids - set(ids), "Controllo JavaScript senza elemento HTML: " + repr(used_ids - set(ids)))
        for key in ["tab-current", "tab-history", "tab-news", "monitor-status",
                    "check-items", "year", "month", "category", "topic", "sort",
                    "enable-notify", "show-more"]:
            self.assertIn(key, ids)

    def test_quality_and_change_history_panels(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        js = (SITE / "assets/app.js").read_text(encoding="utf-8")
        for marker in ["quality-status", "quality-pages", "quality-rows",
                       "quality-dates", "quality-exclusions", "quality-generic",
                       "changes-list", "changes-total"]:
            self.assertIn('id="' + marker + '"', html)
        self.assertIn("renderQuality()", js)
        self.assertIn("renderChanges()", js)

    def test_observatory_integration(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        js = (SITE / "assets/app.js").read_text(encoding="utf-8")
        observatory = (SITE / "assets/osservatorio.js").read_text(encoding="utf-8")
        for marker in ["observatory-heading", "ob-tab-digest", "ob-tab-calendar",
                       "ob-tab-council", "ob-tab-procedures", "ob-panel"]:
            self.assertIn('id="' + marker + '"', html)
        self.assertIn("AlboOsservatorio.render(data)", js)
        self.assertIn("calendarEvents", observatory)
        self.assertIn("filterCalendarEvents", observatory)
        self.assertIn("explainTitle", observatory)
        self.assertIn("approvedFor", observatory)
        self.assertIn("renderProcedures", observatory)

    def test_privacy_and_rss_navigation(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        js = (SITE / "assets/app.js").read_text(encoding="utf-8")
        self.assertIn('rel="alternate" type="application/rss+xml"', html)
        self.assertIn("feed.xml", html)
        self.assertIn("textContent", js)
        self.assertNotIn("innerHTML", js)
        self.assertIn("dateIT", js)


if __name__ == "__main__":
    unittest.main()
