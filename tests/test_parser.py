from datetime import date
import unittest

from albo_monitor.scraper import parse_listing_html, parse_date, page_url


HTML = """
<table>
  <thead>
    <tr><th>Repertorio</th><th>Titolo</th><th>Tipologia</th><th>Richiedente</th><th>Inizio</th><th>Fine</th></tr>
  </thead>
  <tbody>
    <tr>
      <td>2026000500</td>
      <td><a href="/atto/500">Impegno di spesa per servizio</a></td>
      <td>Determina</td>
      <td>Area Tecnica</td>
      <td>29/06/2026</td>
      <td>14/07/2026</td>
    </tr>
  </tbody>
</table>
"""


class ParserTest(unittest.TestCase):
    def test_parse_date(self):
        self.assertEqual(parse_date("29/06/2026"), date(2026, 6, 29))
        self.assertEqual(parse_date("2026-06-29"), date(2026, 6, 29))
        self.assertIsNone(parse_date(""))

    def test_page_url(self):
        self.assertEqual(
            page_url("https://example.com/albo", 2),
            "https://example.com/albo?page=2",
        )

    def test_parse_listing_html(self):
        acts = parse_listing_html(HTML, "https://example.com/albo-pretorio?page=1")
        self.assertEqual(len(acts), 1)
        self.assertEqual(acts[0].repertorio, "2026000500")
        self.assertEqual(acts[0].typology, "Determina")
        self.assertEqual(acts[0].start_date, date(2026, 6, 29))
        self.assertEqual(acts[0].detail_url, "https://example.com/atto/500")




    def test_empty_columns_preserved(self):
        html = """
        <table><thead><tr><th>Repertorio</th><th>Titolo</th><th>Tipologia</th>
        <th>Richiedente</th><th>Inizio pubblicazione</th><th>Fine pubblicazione</th></tr></thead>
        <tbody><tr><td>2026000811</td><td>Manutenzione illuminazione</td>
        <td></td><td></td><td>10/12/2026</td><td>25/12/2026</td></tr></tbody></table>
        """
        acts = parse_listing_html(html, "https://example.com/albo")
        self.assertEqual(len(acts), 1)
        self.assertEqual(acts[0].typology, "")
        self.assertEqual(acts[0].start_date, date(2026, 12, 10))
        self.assertEqual(acts[0].end_date, date(2026, 12, 25))

    def test_reordered_columns_from_header(self):
        html = """
        <table><thead><tr><th>Titolo</th><th>Repertorio</th>
        <th>Fine pubblicazione</th><th>Inizio pubblicazione</th><th>Tipologia</th></tr></thead>
        <tbody><tr><td>Avviso lavori</td><td>2026000812</td>
        <td>25/12/2026</td><td>10/12/2026</td><td>Avviso</td></tr></tbody></table>
        """
        act = parse_listing_html(html, "https://example.com/albo")[0]
        self.assertEqual(act.repertorio, "2026000812")
        self.assertEqual(act.start_date, date(2026, 12, 10))

    def test_incomplete_headers_rejected(self):
        from albo_monitor.scraper import ScraperError
        with self.assertRaises(ScraperError):
            parse_listing_html("<table><thead><tr><th>Repertorio</th><th>Titolo</th></tr></thead>"
                               "<tbody><tr><td>12</td><td>Atto</td></tr></tbody></table>", "https://example.com/albo")

    def test_scan_until_empty_page_and_cap(self):
        from unittest.mock import patch
        from albo_monitor.scraper import scrape_with_quality, ScraperError
        pages = [HTML, HTML.replace("2026000500", "2026000501"), "<table><tbody></tbody></table>"]
        with patch("albo_monitor.scraper.fetch_html", side_effect=pages):
            acts, stats = scrape_with_quality("https://example.com/albo", max_pages=5)
        self.assertEqual(len(acts), 2)
        self.assertEqual(stats["pagine_lette"], 3)
        self.assertTrue(stats["paginazione_completa"])
        with patch("albo_monitor.scraper.fetch_html", side_effect=pages[:2]):
            with self.assertRaises(ScraperError):
                scrape_with_quality("https://example.com/albo", max_pages=2)

if __name__ == "__main__":
    unittest.main()
