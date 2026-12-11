"""Riferimenti di pagina verificati MANUALMENTE, sempre privati e mai pubblicati.

Non scarica file dalla rete, non chiama AI e non valida l'esattezza
delle affermazioni: controlla solo l'esistenza della pagina nel PDF locale.
"""
from __future__ import annotations

import argparse
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlparse

from pypdf import PdfReader

MAX_PDF_BYTES = 8_000_000
MAX_PDF_PAGES = 500
MAX_DOCUMENTS = 5
MAX_REFERENCES = 5
CODE = re.compile(r"^[0-9]{1,12}(?:[/._-][0-9]{2,6})?$")
REVIEWER = re.compile(r"^[a-z0-9][a-z0-9_-]{2,30}$")
SECTIONS = frozenset(("premesse", "motivazioni", "dispositivo",
                      "quadro economico", "allegato", "tabella"))


def official_detail(url) -> bool:
    if not isinstance(url, str):
        return False
    try:
        p = urlparse(url)
        return (p.scheme == "https"
                and p.hostname == "comune.gualtieri.me.it"
                and p.path.startswith("/albo-pretorio/")
                and not p.username and not p.password
                and p.port in (None, 443) and not p.fragment)
    except (ValueError, TypeError):
        return False


def safe_pdf(root: Path, path_string: str) -> bytes:
    """Consente soltanto PDF locali nella cartella non versionata input_privati."""
    if not isinstance(path_string, str) or not path_string.endswith(".pdf"):
        raise ValueError("Percorso PDF non valido")
    private = (root / "input_privati").resolve()
    pdf = (root / path_string).resolve()
    if not pdf.is_relative_to(private) or pdf == private or not pdf.is_file():
        raise ValueError("Il PDF deve essere presente nella cartella privata")
    if pdf.stat().st_size <= 0 or pdf.stat().st_size > MAX_PDF_BYTES:
        raise ValueError("Il PDF supera i limiti previsti")
    data = pdf.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise ValueError("Formato PDF non valido")
    return data


def prepare(payload: dict, root: Path, today: date | None = None) -> dict:
    """Prepara metadati di revisione: non riporta il contenuto del documento."""
    today = today or date.today()
    if (not isinstance(payload, dict) or set(payload) != {"schema", "documenti"}
        or payload["schema"] != 1 or not isinstance(payload["documenti"], list)
        or not 1 <= len(payload["documenti"]) <= MAX_DOCUMENTS):
        raise ValueError("Registro privato non valido")
    output, seen = [], set()
    for doc in payload["documenti"]:
        required = {"codice", "inizio_pubblicazione", "fonte", "file_locale",
                    "revisore_id", "verificato_il", "privacy_verificata", "pagine"}
        if not isinstance(doc, dict) or set(doc) != required:
            raise ValueError("Campi del documento non validi: nessun estratto testuale ammesso")
        if (not isinstance(doc["codice"], str) or not CODE.fullmatch(doc["codice"])
            or not official_detail(doc["fonte"])
            or not isinstance(doc["revisore_id"], str)
            or not REVIEWER.fullmatch(doc["revisore_id"])
            or doc["privacy_verificata"] is not True):
            raise ValueError("Fonte, codice o revisione privacy non valida")
        try:
            begin = date.fromisoformat(doc["inizio_pubblicazione"])
            review_day = date.fromisoformat(doc["verificato_il"])
            if begin > review_day or review_day > today:
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError("Date della verifica non valide") from None
        key = (doc["codice"], doc["inizio_pubblicazione"])
        if key in seen:
            raise ValueError("Documento duplicato")
        seen.add(key)
        body = safe_pdf(root, doc["file_locale"])
        try:
            reader = PdfReader(BytesIO(body), strict=False)
            if reader.is_encrypted or not 1 <= len(reader.pages) <= MAX_PDF_PAGES:
                raise ValueError
            page_count = len(reader.pages)
        except Exception:
            raise ValueError("Impossibile verificare il numero di pagine") from None
        pages = doc["pagine"]
        if not isinstance(pages, list) or not 1 <= len(pages) <= MAX_REFERENCES:
            raise ValueError("Riferimenti di pagina mancanti o eccessivi")
        used_pages, references = set(), []
        for record in pages:
            if (not isinstance(record, dict)
                or set(record) != {"pagina", "sezione", "verificata_visivamente"}
                or type(record["pagina"]) is not int
                or not 1 <= record["pagina"] <= page_count
                or record["sezione"] not in SECTIONS
                or record["verificata_visivamente"] is not True):
                raise ValueError("Pagina o verifica visiva non valida")
            pair = (record["pagina"], record["sezione"])
            if pair in used_pages:
                raise ValueError("Riferimento duplicato")
            used_pages.add(pair)
            references.append(f"PDF pagina {record['pagina']} - {record['sezione']}")
        output.append({
            "codice": doc["codice"],
            "inizio_pubblicazione": doc["inizio_pubblicazione"],
            "fonte": doc["fonte"],
            "riferimenti": references,
            "pagine_documento": page_count,
            "impronta_pdf_sha256": sha256(body).hexdigest(),
            "revisione": {
                "revisore_id": doc["revisore_id"],
                "verificato_il": doc["verificato_il"],
                "privacy_verificata": True,
            },
            "stato": "bozza_da_approvare",
            "verifica_testuale_automatica": False,
        })
    return {"schema": 1, "schede": output}


def example() -> dict:
    """Il modello e' illustrativo e non identifica un atto vero."""
    return {"schema": 1, "documenti": [{
        "codice": "123/2026",
        "inizio_pubblicazione": "2026-12-11",
        "fonte": "https://comune.gualtieri.me.it/albo-pretorio/tipologie/0/pubblicazioni/0-esempio",
        "file_locale": "input_privati/allegati/documento.pdf",
        "revisore_id": "redazione-01",
        "verificato_il": "2026-12-11",
        "privacy_verificata": False,
        "pagine": [{"pagina": 1, "sezione": "dispositivo",
                    "verificata_visivamente": False}],
    }]}


def main() -> int:
    parser = argparse.ArgumentParser(description="Metadati privati di riferimento ai PDF")
    option = parser.add_mutually_exclusive_group(required=True)
    option.add_argument("--modello", action="store_true")
    option.add_argument("--verifica", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    if args.modello:
        destination = root / "input_privati" / "modello_riferimenti.json"
        destination.parent.mkdir(exist_ok=True)
        if destination.exists():
            print("Modello privato gia' presente: nessuna sovrascrittura.")
            return 0
        destination.write_text(json.dumps(example(), ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
        print("Modello di revisione creato nella cartella privata.")
        return 0
    source = root / "input_privati" / "riferimenti_da_verificare.json"
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
        clean = prepare(data, root)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        print("Revisione non completata: verificare i documenti locali e le approvazioni.")
        return 1
    destination = root / "bozze" / "riferimenti_verificati.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(clean, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(f"Riferimenti preparati localmente: {len(clean['schede'])} schede; nessuna pubblicazione.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
