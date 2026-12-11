"""OCR pilota opt-in: solo aggregati, nessun PDF o trascrizione pubblicata."""
from __future__ import annotations

import argparse
from collections import Counter
from io import BytesIO
import math
import subprocess

import pypdfium2 as pdfium
import requests

from verifica_pdf import MAX_HTML, MAX_PDF, SAMPLES, classify_pdf, get_bounded, pdf_links

# Un solo documento e una sola pagina OCR per esecuzione.
MAX_OCR_PAGES = 1
MAX_RENDER_PIXELS = 4_000_000
RENDER_SCALE = 1.5
MIN_OCR_CHARS = 120
OCR_TIMEOUT = 25


def render_first_page(data: bytes) -> bytes | None:
    """Renderizza direttamente in memoria: nessun file immagine o PDF temporaneo."""
    if not isinstance(data, bytes) or not data.startswith(b"%PDF-") or len(data) > MAX_PDF:
        return None
    try:
        doc = pdfium.PdfDocument(data)
        try:
            if len(doc) < MAX_OCR_PAGES:
                return None
            page = doc[0]
            try:
                width, height = page.get_size()
                if (not math.isfinite(width) or not math.isfinite(height)
                    or width <= 0 or height <= 0
                    or width * height * RENDER_SCALE ** 2 > MAX_RENDER_PIXELS):
                    return None
                bitmap = page.render(scale=RENDER_SCALE)
                try:
                    image = bitmap.to_pil()
                    try:
                        buf = BytesIO()
                        image.save(buf, format="PNG")
                        return buf.getvalue()
                    finally:
                        image.close()
                finally:
                    bitmap.close()
            finally:
                page.close()
        finally:
            doc.close()
    except Exception:
        # Non esportare eccezioni potenzialmente contenenti dati PDF nei log.
        return None


def recognize_png(png_bytes: bytes) -> str:
    """Tesseract locale via pipe: elabora il testo senza salvarlo o mostrarlo."""
    if not png_bytes or len(png_bytes) > 15_000_000:
        return "ocr_non_disponibile"
    try:
        completed = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "ita", "--psm", "3"],
            input=png_bytes, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=OCR_TIMEOUT, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "ocr_non_disponibile"
    if completed.returncode != 0:
        return "ocr_non_disponibile"
    count = sum(ch.isalnum() for ch in completed.stdout.decode("utf-8", errors="replace"))
    return "ocr_testo_rilevato" if count >= MIN_OCR_CHARS else "ocr_testo_insufficiente"


def probe_pdf(data: bytes) -> str:
    """Esegue OCR esclusivamente quando l'estrazione normale e' insufficiente."""
    kind = classify_pdf(data)
    if kind == "testo_leggibile":
        return "ocr_non_necessario"
    if kind != "testo_scarso_o_scansione":
        return "pdf_non_idoneo"
    png = render_first_page(data)
    if png is None:
        return "render_non_disponibile"
    return recognize_png(png)


def run_live() -> int:
    """Campione ristretto agli stessi due atti selezionati nel pilota PDF."""
    stats = Counter()
    ocr_attempted = False
    with requests.Session() as session:
        for detail_page in SAMPLES:
            html, _status = get_bounded(session, detail_page, MAX_HTML, html=True)
            if html is None:
                stats["pagine_non_disponibili"] += 1
                continue
            stats["pagine_raggiunte"] += 1
            pdfs = pdf_links(html.decode("utf-8", errors="replace"), detail_page)
            if not pdfs:
                stats["pagine_senza_pdf"] += 1
                continue
            stats["pagine_con_pdf"] += 1
            if ocr_attempted:
                continue
            content, _outcome = get_bounded(session, pdfs[0], MAX_PDF)
            if content is None:
                stats["pdf_non_esaminati"] += 1
                continue
            kind = classify_pdf(content)
            if kind == "testo_leggibile":
                stats["pdf_testuali"] += 1
                continue
            if kind != "testo_scarso_o_scansione":
                stats["pdf_non_idonei"] += 1
                continue
            ocr_attempted = True
            stats["ocr_tentativi"] += 1
            stats[probe_pdf(content)] += 1

    # Solo contatori: mai URL, titoli, nomi, testo, immagini, file o PDF.
    for name in (
        "pagine_raggiunte", "pagine_con_pdf", "pagine_senza_pdf",
        "pagine_non_disponibili", "pdf_testuali", "pdf_non_esaminati",
        "pdf_non_idonei", "ocr_tentativi", "ocr_testo_rilevato",
        "ocr_testo_insufficiente", "ocr_non_disponibile",
        "render_non_disponibile", "pdf_non_idoneo", "ocr_non_necessario",
    ):
        print(f"ocr_pilota_{name}={stats[name]}")
    return 0 if stats["ocr_tentativi"] == 1 and (
        stats["ocr_testo_rilevato"] or stats["ocr_testo_insufficiente"]
    ) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="OCR locale di prova su un PDF preselezionato")
    parser.add_argument("--live", action="store_true", help="consente la verifica remota ristretta")
    args = parser.parse_args()
    if not args.live:
        print("Nessun PDF consultato: il test remoto richiede --live.")
        return 0
    return run_live()


if __name__ == "__main__":
    raise SystemExit(main())
