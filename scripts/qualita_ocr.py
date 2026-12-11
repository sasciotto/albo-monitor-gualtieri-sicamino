"""Benchmark OCR con testo fittizio noto: metriche numeriche, mai atti reali nei log."""
from __future__ import annotations

import argparse
import csv
from io import BytesIO, StringIO
import re
import subprocess
import unicodedata

from PIL import Image, ImageDraw, ImageFont

SAMPLE = (
    "COMUNE DI PROVA - UFFICIO TECNICO",
    "DETERMINAZIONE NUMERO 42 DEL 2026",
    "Oggetto: manutenzione ordinaria dell illuminazione pubblica.",
    "Il responsabile approva la relazione tecnica del progetto.",
    "La procedura prevede una fase di verifica documentale.",
    "Il provvedimento e pubblicato all albo per quindici giorni.",
)
MAX_SAMPLE_CHARS = 3500
BENCHMARK_TIMEOUT = 25
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def words(value: str) -> list[str]:
    if not isinstance(value, str) or len(value) > MAX_SAMPLE_CHARS:
        raise ValueError("Campione OCR non valido")
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return re.findall(r"\w+", normalized, flags=re.UNICODE)


def edit_distance(a, b) -> int:
    """Levenshtein su simboli o parole, con memoria lineare."""
    if len(b) > len(a):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1] + 1, previous[j] + 1,
                           previous[j - 1] + int(x != y)))
        previous = row
    return previous[-1]


def accuracy(reference: str, recognized: str) -> dict:
    """CER e WER hanno significato solo con un riferimento umano noto."""
    expected, actual = words(reference), words(recognized)
    if not expected:
        raise ValueError("Riferimento vuoto")
    a, b = " ".join(expected), " ".join(actual)
    return {
        "cer": round(edit_distance(a, b) / len(a), 4),
        "wer": round(edit_distance(expected, actual) / len(expected), 4),
        "parole_riferimento": len(expected),
        "pagina": 1,
    }


def tsv_indicators(tsv: bytes) -> dict:
    """Tesseract TSV: restituisce solo indicatori, mai il testo riconosciuto."""
    if not isinstance(tsv, bytes) or len(tsv) > 5_000_000:
        raise ValueError("Dati TSV non idonei")
    reader = csv.DictReader(StringIO(tsv.decode("utf-8", errors="replace")), delimiter="\t")
    if not {"level", "conf", "text"} <= set(reader.fieldnames or []):
        raise ValueError("Formato TSV non valido")
    confidence = []
    for row in reader:
        if row.get("level") != "5" or not words(row.get("text") or ""):
            continue
        try:
            value = float(row["conf"])
        except (ValueError, KeyError, TypeError):
            continue
        if 0 <= value <= 100:
            confidence.append(value)
    return {
        "parole_riconosciute": len(confidence),
        "confidenza_media_indicativa": round(sum(confidence) / len(confidence), 1)
        if confidence else None,
    }


def fixture_png() -> bytes:
    """Pagina artificiale con testo controllato, non proveniente dall'Albo."""
    font = ImageFont.truetype(FONT, 27)
    image = Image.new("RGB", (1400, 600), "white")
    try:
        canvas = ImageDraw.Draw(image)
        for i, line in enumerate(SAMPLE):
            canvas.text((40, 60 + i * 70), line, fill="black", font=font)
        output = BytesIO()
        image.save(output, format="PNG")
        return output.getvalue()
    finally:
        image.close()


def benchmark() -> dict:
    png = fixture_png()
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "ita", "--psm", "6"],
            input=png, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            check=False, timeout=BENCHMARK_TIMEOUT,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Benchmark OCR non disponibile") from None
    if result.returncode:
        raise RuntimeError("Benchmark OCR non riuscito")
    return accuracy("\n".join(SAMPLE), result.stdout.decode("utf-8", errors="replace"))


def main():
    parser = argparse.ArgumentParser(description="Confronto OCR con testo sintetico")
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    if not args.benchmark:
        print("Nessuna elaborazione: attivare --benchmark.")
        return 0
    try:
        report = benchmark()
    except Exception:
        print("benchmark_ocr_esito=non_disponibile")
        return 1
    print(f"benchmark_ocr_cer_percento={report['cer'] * 100:.2f}")
    print(f"benchmark_ocr_wer_percento={report['wer'] * 100:.2f}")
    print(f"benchmark_ocr_pagina={report['pagina']}")
    # Il superamento prova soltanto questo campione artificiale, non gli atti reali.
    ok = report["cer"] <= 0.15 and report["wer"] <= 0.30
    print("benchmark_ocr_esito=" + ("superato" if ok else "da_migliorare"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
