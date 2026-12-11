"""Pilota PDF: solo contatori, nessun documento o testo salvato nei log."""
from __future__ import annotations

import argparse
from collections import Counter
from io import BytesIO
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

ALBO_HOST = "comune.gualtieri.me.it"
STORAGE_HOST = "mycity.s3.sbg.io.cloud.ovh.net"
ALLOWED = {ALBO_HOST, STORAGE_HOST}
MAX_HTML = 1_000_000
MAX_PDF = 8_000_000
SAMPLES = (
    "https://comune.gualtieri.me.it/albo-pretorio/tipologie/61466/pubblicazioni/3692662-lavori-riqualificazione-adeguamento-impianto",
    "https://comune.gualtieri.me.it/albo-pretorio/tipologie/62758/pubblicazioni/3693407-variazione-assestamento-generale-bilancio",
)
HEADERS = {"User-Agent": "AlboMonitorPdfPilot/1.0 (verifica tecnica documenti pubblici)"}


def approved_https(url: str, host: str | None = None) -> bool:
    if not isinstance(url, str):
        return False
    try:
        p = urlparse(url)
        return (p.scheme == "https"
                and p.hostname in ({host} if host else ALLOWED)
                and p.username is None and p.password is None
                and p.port in (None, 443) and bool(p.path) and not p.fragment)
    except (ValueError, TypeError):
        return False


def pdf_links(html: str, page_url: str) -> list[str]:
    if not approved_https(page_url, ALBO_HOST):
        return []
    links = []
    for element in BeautifulSoup(html, "html.parser").select("a[href]"):
        href = element.get("href", "")
        if not isinstance(href, str):
            continue
        url = urljoin(page_url, href)
        label = element.get_text(" ", strip=True).casefold()
        if approved_https(url) and (urlparse(url).path.lower().endswith(".pdf") or label.endswith(".pdf")):
            if url not in links:
                links.append(url)
            if len(links) == 3:
                break
    return links


def classify_pdf(data: bytes) -> str:
    if not isinstance(data, bytes) or not data.startswith(b"%PDF-"):
        return "formato_non_pdf"
    try:
        reader = PdfReader(BytesIO(data), strict=False)
        if reader.is_encrypted:
            return "protetto"
        if len(reader.pages) == 0:
            return "pdf_non_leggibile"
        count = sum(len((reader.pages[n].extract_text() or "").strip())
                    for n in range(min(3, len(reader.pages))))
        return "testo_leggibile" if count >= 120 else "testo_scarso_o_scansione"
    except Exception:
        return "pdf_non_leggibile"


def get_bounded(session, url: str, max_bytes: int, html: bool = False) -> tuple[bytes | None, str]:
    if not approved_https(url, ALBO_HOST if html else None):
        return None, "url_non_autorizzato"
    try:
        with session.get(url, timeout=20, stream=True, allow_redirects=False,
                         headers=HEADERS) as response:
            if response.status_code != 200:
                return None, "non_disponibile"
            if html and "html" not in response.headers.get("content-type", "").casefold():
                return None, "formato_non_html"
            size = response.headers.get("content-length", "")
            if size.isdigit() and int(size) > max_bytes:
                return None, "troppo_grande"
            content = bytearray()
            for chunk in response.iter_content(chunk_size=65536):
                content.extend(chunk)
                if len(content) > max_bytes:
                    return None, "troppo_grande"
            return bytes(content), "ok"
    except requests.RequestException:
        return None, "non_disponibile"


def run_live() -> int:
    stats = Counter()
    with requests.Session() as session:
        for page in SAMPLES:
            body, status = get_bounded(session, page, MAX_HTML, html=True)
            if body is None:
                stats["pagina_" + status] += 1
                continue
            stats["pagine_accessibili"] += 1
            links = pdf_links(body.decode("utf-8", errors="replace"), page)
            if not links:
                stats["nessun_pdf_individuato"] += 1
                continue
            stats["pagine_con_pdf"] += 1
            content, outcome = get_bounded(session, links[0], MAX_PDF)
            stats[classify_pdf(content) if content is not None else "pdf_" + outcome] += 1
    # Soltanto dati aggregati: nessun titolo, nome, link, testo o file.
    for name in ("pagine_accessibili", "pagine_con_pdf", "testo_leggibile",
                 "testo_scarso_o_scansione", "protetto", "pdf_troppo_grande",
                 "pdf_non_disponibile", "pagina_non_disponibile",
                 "nessun_pdf_individuato", "formato_non_pdf", "pdf_non_leggibile"):
        print("pilota_" + name + "=" + str(stats[name]))
    good = stats["testo_leggibile"] + stats["testo_scarso_o_scansione"]
    print("pilota_esito=" + ("campione_verificato" if good else "campione_non_conclusivo"))
    return 0 if good else 1


def main():
    parser = argparse.ArgumentParser(description="Verifica tecnica PDF, senza salvataggio")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if not args.live:
        print("Nessuna rete: usare --live per il test sui due atti preselezionati.")
        return 0
    return run_live()


if __name__ == "__main__":
    raise SystemExit(main())
