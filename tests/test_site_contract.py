"""Contratti delle quattro pagine: navigazione, sezioni, DOM e accessibilità."""
import re
import unittest
from pathlib import Path

SITE = Path("site")
PAGES = {
    "index.html": ("pubblicazioni", ["assets/app.js"]),
    "controllo.html": ("controllo", ["assets/controllo.js"]),
    "osservatorio.html": ("osservatorio", ["assets/osservatorio-page.js"]),
    "laboratorio.html": ("laboratorio", ["assets/laboratorio.js"]),
}


def read(path):
    return (SITE / path).read_text(encoding="utf-8")


class SiteContractTests(unittest.TestCase):
    def test_nav_and_document_structure(self):
        for page, (active, scripts) in PAGES.items():
            with self.subTest(page=page):
                html = read(page)
                self.assertEqual(html.count('<main '), 1)
                self.assertEqual(html.count('<h1 '), 1)
                self.assertIn('href="#contenuto"', html)
                ids = re.findall(r'\bid="([^"]+)"', html)
                self.assertEqual(len(ids), len(set(ids)), f"ID duplicati: {page}")
                self.assertIn('aria-current="page"', html)
                self.assertEqual(html.count('aria-current="page"'), 1)
                self.assertIn('data-nav="' + active + '" aria-current="page"', html)
                for target in PAGES:
                    self.assertIn('href="./' + target + '"', html)
                for script in scripts:
                    self.assertIn('./' + script, html)
                self.assertIn('rel="noopener noreferrer"', html)
                for target in re.findall(r'(?:aria-labelledby|aria-controls|for)="([^"]+)"', html):
                    self.assertIn(target, ids, f"Riferimento non trovato {target}: {page}")

    def test_home_places_publications_first(self):
        html = read("index.html")
        self.assertIn('<h1 id="titolo-pagina">Esplora le pubblicazioni</h1>', html)
        self.assertLess(html.index('class="workspace"'), html.index('class="overview"'))
        self.assertIn('id="tab-current"', html)
        self.assertIn('id="tab-history"', html)
        self.assertIn('id="tab-news"', html)
        self.assertIn('id="enable-notify"', html)
        self.assertIn('id="show-more"', html)
        for moved in ["monitor-status", "quality-heading", "changes-heading",
                      "ob-tab-council", "ob-tab-calendar"]:
            self.assertNotIn('id="' + moved + '"', html)
        self.assertIn('rel="alternate" type="application/rss+xml"', html)
        self.assertIn("feed.xml", html)
        self.assertIn('id="diagnostic-card"', html)
        self.assertIn('id="diagnostic-state"', html)
        self.assertIn('id="diagnostic-detail"', html)
        self.assertIn('id="diagnostic-last-success"', html)
        self.assertIn('href="./controllo.html" class="diagnostic-link"', html)
        self.assertLess(html.index('id="diagnostic-card"'), html.index('<h1 id="titolo-pagina">'))
        self.assertLess(html.index('id="diagnostic-card"'), html.index('class="workspace"'))
        self.assertLess(html.index('id="diagnostic-card"'), html.index('class="overview"'))
        self.assertIn('assets/diagnostica.js', html)
        self.assertLess(html.index('assets/diagnostica.js'), html.index('assets/app.js'))

    def test_control_holds_all_three_diagnostics(self):
        html=read("controllo.html")
        for marker in ["monitor-heading", "monitor-status", "last-success", "next-window",
                       "check-items", "quality-heading", "quality-status", "quality-pages",
                       "quality-rows", "quality-dates", "quality-exclusions", "quality-generic",
                       "changes-heading", "changes-list", "changes-total", "control-refresh",
                       "control-alert"]:
            self.assertIn('id="' + marker + '"', html)
        self.assertLess(html.index('id="monitor-heading"'), html.index('id="quality-heading"'))
        self.assertLess(html.index('id="quality-heading"'), html.index('id="changes-heading"'))
        self.assertNotIn("./assets/app.js", html)

    def test_observatory_has_independent_view(self):
        html=read("osservatorio.html")
        script=read("assets/osservatorio.js")
        loader=read("assets/osservatorio-page.js")
        for marker in ["observatory-heading", "ob-tab-digest", "ob-tab-calendar",
                       "ob-tab-council", "ob-tab-procedures", "ob-panel", "observatory-refresh"]:
            self.assertIn('id="' + marker + '"', html)
        for fn in ["calendarEvents", "filterCalendarEvents", "explainTitle",
                   "approvedFor", "renderProcedures"]:
            self.assertIn(fn, script)
        self.assertIn("AlboOsservatorio.render(data)", loader)
        self.assertNotIn("./assets/app.js", html)

    def test_selectors_exist_on_their_own_page(self):
        pairs = [("index.html","assets/app.js"),
                 ("controllo.html","assets/controllo.js"),
                 ("osservatorio.html","assets/osservatorio-page.js"),
                 ("laboratorio.html","assets/laboratorio.js")]
        for page, script in pairs:
            ids = set(re.findall(r'\bid="([^"]+)"', read(page)))
            used = set(re.findall(r'\bel\("([^"]+)"\)', read(script)))
            self.assertFalse(used - ids, f"Controllo JavaScript senza elemento HTML in {page}: {used - ids}")

    def test_all_js_assets_exist_and_no_html_injection(self):
        for page in PAGES:
            html = read(page)
            for asset in re.findall(r'src="\.\/(assets\/[^"?]+\.js)(?:\?[^"]*)?"', html):
                self.assertTrue((SITE / asset).exists(), f"Script mancante: {asset}")
        for script in ["assets/app.js", "assets/controllo.js",
                       "assets/osservatorio.js", "assets/osservatorio-page.js",
                       "assets/diagnostica.js", "assets/laboratorio.js"]:
            code = read(script)
            self.assertNotIn("innerHTML", code)
            if script != "assets/diagnostica.js":
                self.assertIn("textContent", code)
            else:
                self.assertIn("function evaluate(", code)

    def test_lab_is_local_only_and_requires_manual_checks(self):
        html = read("laboratorio.html")
        script = read("assets/laboratorio.js")
        self.assertIn('id="lab-pilot-title"', html)
        self.assertIn("DD_733_2026.pdf", html)
        self.assertIn("2026001276", html)
        self.assertIn("scripts/ocr_test_locale.py", html)
        for marker in ["lab-file", "lab-preview", "lab-open-pdf", "lab-ocr",
                       "lab-reference", "lab-page", "lab-section", "lab-compare",
                       "lab-reset", "lab-results", "lab-visual-check",
                       "lab-privacy-check", "lab-export", "lab-error"]:
            self.assertIn('id="' + marker + '"', html)
        self.assertIn('accept=".pdf,application/pdf"', html)
        self.assertIn("connect-src 'none'", html)
        self.assertIn('object-src blob:', html)
        self.assertIn('metadataOnly', script)
        self.assertIn('file.slice(0, 5).arrayBuffer()', script)
        self.assertIn('URL.revokeObjectURL', script)
        self.assertIn('exportButton.disabled', script)
        for forbidden in ('fetch(', 'XMLHttpRequest', 'localStorage',
                          'sessionStorage', 'sendBeacon', 'innerHTML'):
            self.assertNotIn(forbidden, script)
        self.assertNotIn('https://cdn.', html)
        self.assertNotIn('OPENAI_API_KEY', html + script)

    def test_scripts_use_only_public_data(self):
        for script in ["assets/app.js", "assets/controllo.js", "assets/osservatorio-page.js"]:
            self.assertIn("./data/albo.json", read(script))
        self.assertIn("./data/sedute.json", read("assets/osservatorio.js"))
        self.assertNotIn("OPENAI_API_KEY", read("assets/osservatorio-page.js"))
        self.assertIn("AlboDiagnostica.evaluate", read("assets/app.js"))
        self.assertNotIn("OPENAI_API_KEY", read("assets/diagnostica.js"))


if __name__ == "__main__":
    unittest.main()
