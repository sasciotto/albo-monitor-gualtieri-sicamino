"""Verifica i file di pubblicazione prima del deploy, senza accesso al web."""
import argparse
import json
from pathlib import Path
from datetime import date
from urllib.parse import urlparse
from xml.etree import ElementTree as ET


def verify(site: Path, archive: Path) -> dict:
    data = json.loads((site / "data/albo.json").read_text(encoding="utf-8"))
    history = json.loads(archive.read_text(encoding="utf-8"))["items"]
    if data["stato"] != "ok":
        raise ValueError("Acquisizione non riuscita: nessun deploy di dati obsoleti")
    if len(data["archivio"]) != len(history):
        raise ValueError("Archivio del sito incoerente con quello persistito")
    if any("titolo" in item or "requester" in item for item in history):
        raise ValueError("Lo storico contiene un titolo o un richiedente")
    for item in data["pubblicazioni"]:
        if not {"codice", "titolo", "inizio_pubblicazione", "fine_pubblicazione"} <= set(item):
            raise ValueError("Campi di pubblicazione mancanti")
    for item in data["novita"]:
        if not any(x["codice"] == item["codice"] and x["inizio_pubblicazione"] == item["inizio_pubblicazione"] for x in data["pubblicazioni"]):
            raise ValueError("Novita' non corrente")
    if len(data["monitoraggio"]["controlli"]) == 0:
        raise ValueError("Cronologia controlli non disponibile")
    quality = data.get("qualita", {})
    if not quality.get("paginazione_completa"):
        raise ValueError("Scansione dell'Albo non verificata come completa")
    if not isinstance(quality.get("pagine_lette"), int) or quality["pagine_lette"] < 1:
        raise ValueError("Diagnostica pagine non valida")
    if any("titolo" in entry or "link_istituzionale" in entry
           for entry in data.get("variazioni", [])):
        raise ValueError("Il registro variazioni contiene dati non necessari")
    meetings = json.loads((site / "data/sedute.json").read_text(encoding="utf-8"))
    if meetings.get("schema") != 1 or not isinstance(meetings.get("sedute"), list):
        raise ValueError("Registro convocazioni del Consiglio non valido")
    for meeting in meetings["sedute"]:
        try:
            date.fromisoformat(meeting["data"])
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError("Data seduta non valida") from exc
        url = urlparse(meeting.get("fonte", ""))
        if url.scheme != "https" or url.hostname != "comune.gualtieri.me.it":
            raise ValueError("Fonte della convocazione non istituzionale")
        if meeting.get("punti_verificati") != []:
            raise ValueError("Punti del Consiglio non supportati da contenuti verificati")
    rss = ET.parse(site / "feed.xml").getroot()
    if rss.tag != "rss":
        raise ValueError("Feed RSS non valido")
    for item in rss.findall("./channel/item"):
        if not item.findtext("title") or not item.findtext("guid"):
            raise ValueError("Voce feed RSS incompleta")
    return {"correnti": len(data["pubblicazioni"]),
            "archivio": len(data["archivio"]),
            "novita": len(data["novita"]),
            "rss": len(rss.findall("./channel/item"))}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--site", type=Path, default=Path("site"))
    p.add_argument("--history", type=Path, default=Path("history/index.json"))
    args = p.parse_args()
    print("Validazione contenuto pubblico:", verify(args.site, args.history))
