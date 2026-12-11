"""Estrazione OCR locale per il Laboratorio PDF (nessun invio, nessun log del testo).

Usare solo con file che si e' autorizzati a esaminare. Il risultato puo'
contenere dati personali e rimane nella directory ignorata input_privati.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from confronto_ocr_privato import render_page, recognize_page
from riferimenti_pdf import safe_pdf


def local_ocr(root: Path, file_path: str, page: int, approved: bool) -> Path:
    """Prepara in locale una singola pagina OCR per la revisione manuale."""
    if approved is not True:
        raise ValueError("Prima occorre verificare il trattamento del documento.")
    if type(page) is not int or page not in (1, 2, 3):
        raise ValueError("La pagina deve essere compresa fra 1 e 3.")
    body = safe_pdf(root, file_path)
    image = render_page(body, page)
    extracted = recognize_page(image)
    if not extracted.strip():
        raise ValueError("La pagina non contiene testo OCR utilizzabile.")
    private = (root / "input_privati").resolve()
    destination = (private / "ocr_pagine" / f"pagina_{page}.txt").resolve()
    if not destination.is_relative_to(private):
        raise ValueError("Percorso di destinazione non valido.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Protegge una revisione gia' salvata da sovrascritture accidentali.
    with destination.open("x", encoding="utf-8") as handle:
        handle.write(extracted)
    return destination


def main() -> int:
    parser = argparse.ArgumentParser(description="OCR locale senza pubblicazione")
    parser.add_argument("--file", default="input_privati/allegati/campione.pdf",
                        help="PDF locale nella cartella input_privati")
    parser.add_argument("--pagina", type=int, default=1)
    parser.add_argument("--conferma-trattamento", action="store_true",
                        help="Conferma di aver verificato la liceita' del trattamento locale")
    args = parser.parse_args()
    try:
        local_ocr(Path.cwd(), args.file, args.pagina, args.conferma_trattamento)
    except FileExistsError:
        print("Testo OCR gia' presente: non sovrascritto.")
        return 1
    except (OSError, ValueError):
        print("OCR locale non completato: controllare PDF, pagina, dipendenze e autorizzazione.")
        return 1
    print("OCR della pagina preparato in input_privati/ocr_pagine, senza pubblicazione.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
