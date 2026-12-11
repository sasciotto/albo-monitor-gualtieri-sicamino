"""Confronto OCR con trascrizione umana locale. Non scarica o pubblica documenti.

La revisione riguarda esclusivamente la pagina indicata, non approva
contenuti amministrativi e non invia PDF o testo a servizi esterni.
"""
from __future__ import annotations

import argparse
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess

import pypdfium2 as pdfium

from qualita_ocr import accuracy, words, MAX_SAMPLE_CHARS
from riferimenti_pdf import CODE, REVIEWER, SECTIONS, official_detail, safe_pdf

MAX_PAGES = 3
MAX_DOCUMENTS = 3
MAX_PIXELS = 4_000_000
SCALE = 1.5
MIN_REFERENCE_WORDS = 60
MAX_REFERENCE_BYTES = 12_000
MAX_OCR_SECONDS = 25
CER_LIMIT = 0.10
WER_LIMIT = 0.20


def safe_reference(root: Path, relative: object) -> str:
    """Consente trascrizioni soltanto in input_privati senza collegamenti esterni."""
    if not isinstance(relative, str) or not relative.endswith(".txt"):
        raise ValueError("Percorso trascrizione non valido")
    private = (root / "input_privati").resolve()
    target = (root / relative).resolve()
    if not target.is_relative_to(private) or not target.is_file():
        raise ValueError("Trascrizione fuori dalla cartella privata")
    if target.stat().st_size > MAX_REFERENCE_BYTES or target.stat().st_size == 0:
        raise ValueError("Trascrizione non idonea")
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise ValueError("Trascrizione non leggibile") from None
    if len(text) > MAX_SAMPLE_CHARS or len(words(text)) < MIN_REFERENCE_WORDS:
        raise ValueError("Trascrizione di pagina insufficiente o eccessiva")
    return text


def render_page(data: bytes, page_no: int) -> bytes:
    """Render della sola pagina richiesta, interamente in memoria."""
    if type(page_no) is not int or not 1 <= page_no <= MAX_PAGES:
        raise ValueError("Numero pagina fuori dal campione")
    try:
        doc = pdfium.PdfDocument(data)
        try:
            if len(doc) < page_no:
                raise ValueError("Pagina non presente")
            page = doc[page_no - 1]
            try:
                width, height = page.get_size()
                if (not math.isfinite(width) or not math.isfinite(height)
                    or width <= 0 or height <= 0
                    or width * height * SCALE * SCALE > MAX_PIXELS):
                    raise ValueError("Pagina troppo grande")
                bitmap = page.render(scale=SCALE)
                try:
                    image = bitmap.to_pil()
                    try:
                        output = BytesIO()
                        image.save(output, format="PNG")
                        return output.getvalue()
                    finally:
                        image.close()
                finally:
                    bitmap.close()
            finally:
                page.close()
        finally:
            doc.close()
    except ValueError:
        raise
    except Exception:
        raise ValueError("Impossibile renderizzare la pagina") from None


def recognize_page(png: bytes) -> str:
    """Estrae testo Tesseract soltanto in memoria; mai in console o repository."""
    try:
        proc = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "ita", "--psm", "3"],
            input=png, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=MAX_OCR_SECONDS, check=False,
        )
        if proc.returncode:
            raise ValueError
        text = proc.stdout.decode("utf-8", errors="replace")
        if len(text) > MAX_SAMPLE_CHARS:
            raise ValueError
        return text
    except (ValueError, OSError, subprocess.TimeoutExpired):
        raise ValueError("Testo OCR non valutabile") from None


def compare(payload: dict, root: Path, today: date | None = None) -> dict:
    today = today or date.today()
    if (not isinstance(payload, dict) or set(payload) != {"schema", "documenti"}
        or payload.get("schema") != 1
        or not isinstance(payload.get("documenti"), list)
        or not 1 <= len(payload["documenti"]) <= MAX_DOCUMENTS):
        raise ValueError("Registro di revisione non valido")
    output, seen = [], set()
    required = {
        "codice", "inizio_pubblicazione", "fonte", "file_locale",
        "trascrizione_revisionata", "pagina", "sezione", "revisore_id",
        "verificato_il", "privacy_verificata", "verificata_visivamente",
    }
    for item in payload["documenti"]:
        if not isinstance(item, dict) or set(item) != required:
            raise ValueError("Campi di revisione mancanti o inattesi")
        if (not isinstance(item["codice"], str) or not CODE.fullmatch(item["codice"])
            or not official_detail(item["fonte"])
            or not isinstance(item["revisore_id"], str)
            or not REVIEWER.fullmatch(item["revisore_id"])
            or type(item["pagina"]) is not int or not 1 <= item["pagina"] <= MAX_PAGES
            or item["sezione"] not in SECTIONS
            or item["privacy_verificata"] is not True
            or item["verificata_visivamente"] is not True):
            raise ValueError("Attestazioni di revisione mancanti o non valide")
        try:
            start = date.fromisoformat(item["inizio_pubblicazione"])
            reviewed = date.fromisoformat(item["verificato_il"])
            if not start <= reviewed <= today:
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError("Date della revisione non valide") from None
        key = (item["codice"], item["inizio_pubblicazione"], item["pagina"])
        if key in seen:
            raise ValueError("Pagina gia' presente nel campione")
        seen.add(key)
        pdf = safe_pdf(root, item["file_locale"])
        reference = safe_reference(root, item["trascrizione_revisionata"])
        extracted = recognize_page(render_page(pdf, item["pagina"]))
        scores = accuracy(reference, extracted)
        ok = (scores["cer"] <= CER_LIMIT and scores["wer"] <= WER_LIMIT)
        output.append({
            "codice": item["codice"],
            "inizio_pubblicazione": item["inizio_pubblicazione"],
            "fonte": item["fonte"],
            "pagina": item["pagina"],
            "sezione": item["sezione"],
            "impronta_pdf_sha256": sha256(pdf).hexdigest(),
            "cer": scores["cer"],
            "wer": scores["wer"],
            "parole_riferimento": scores["parole_riferimento"],
            "riscontro_ocr": "allineamento_campione" if ok else "da_ricontrollare",
            "revisione": {
                "revisore_id": item["revisore_id"],
                "verificato_il": item["verificato_il"],
                "privacy_verificata": True,
                "verificata_visivamente": True,
            },
            "stato": "bozza_privata_non_approvata",
            "pubblicazione_autorizzata": False,
        })
    return {"schema": 1, "riscontri": output}


def example() -> dict:
    """Esempio non approvato: sostituire i segnaposto localmente."""
    return {"schema": 1, "documenti": [{
        "codice": "2026001276",
        "inizio_pubblicazione": "2026-12-02",
        "fonte": "https://comune.gualtieri.me.it/albo-pretorio/tipologie/61466/pubblicazioni/3692662-lavori-riqualificazione-adeguamento-impianto",
        "file_locale": "input_privati/allegati/campione.pdf",
        "trascrizione_revisionata": "input_privati/trascrizioni/pagina_1.txt",
        "pagina": 1,
        "sezione": "premesse",
        "revisore_id": "redazione-01",
        "verificato_il": "2026-12-11",
        "privacy_verificata": False,
        "verificata_visivamente": False,
    }]}


def main() -> int:
    parser = argparse.ArgumentParser(description="Confronto OCR con trascrizione verificata")
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--modello", action="store_true")
    choice.add_argument("--confronta", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    if args.modello:
        target = root / "input_privati" / "modello_confronto_ocr.json"
        target.parent.mkdir(exist_ok=True)
        if target.exists():
            print("Modello privato gia' presente; non sovrascritto.")
            return 0
        target.write_text(json.dumps(example(), ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
        print("Modello creato nella cartella privata.")
        return 0
    source = root / "input_privati" / "confronto_ocr.json"
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
        report = compare(payload, root)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        print("Confronto non completato: controllare trascrizione, file e revisione.")
        return 1
    target = root / "bozze" / "riscontro_ocr_privato.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(f"Riscontri preparati: {len(report['riscontri'])}; nessun testo pubblicato.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
