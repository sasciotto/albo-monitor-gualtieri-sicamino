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
    source = "https://comune.gualtieri.me.it/albo-pretorio"
    if any(item.get("link_istituzionale") != source for item in history):
        raise ValueError("Lo storico contiene URL dettagliati o descrittivi")
    for item in data["pubblicazioni"]:
        if not {"codice", "titolo", "inizio_pubblicazione", "fine_pubblicazione"} <= set(item):
            raise ValueError("Campi di pubblicazione mancanti")
    current_keys = {(x["codice"], x["inizio_pubblicazione"]) for x in data["pubblicazioni"]}
    for item in data["novita"]:
        if (item["codice"], item["inizio_pubblicazione"]) not in current_keys:
            raise ValueError("Novita' non corrente")
    for item in data["archivio"]:
        key = (item["codice"], item["inizio_pubblicazione"])
        if key not in current_keys and item.get("link_istituzionale") != source:
            raise ValueError("Archivio scaduto con collegamento descrittivo")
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
        agenda = meeting.get("punti_verificati", [])
        if not isinstance(agenda, list) or len(agenda) > 20:
            raise ValueError("Numero punti consiliari non valido")
        for point in agenda:
            if not isinstance(point, dict) or point.get("stato") not in (
                "previsto", "discusso_documentato", "deliberato_documentato"
            ):
                raise ValueError("Stato del punto consiliare non verificabile")
            title = point.get("titolo_sintetico")
            if not isinstance(title, str) or not 5 <= len(title) <= 150:
                raise ValueError("Titolo sintetico del punto non valido")
            source = urlparse(point.get("fonte", ""))
            if source.scheme != "https" or source.hostname != "comune.gualtieri.me.it":
                raise ValueError("Fonte punto consiliare non istituzionale")
    live = {(x["codice"], x["inizio_pubblicazione"]): x for x in data["pubblicazioni"]}
    for card in data.get("schede_approvate", []):
        act = live.get((card.get("codice"), card.get("inizio_pubblicazione")))
        if not act or card.get("fonte") != act.get("link_istituzionale"):
            raise ValueError("Scheda approvata fuori dalla pubblicazione corrente")
        if card.get("metodo") != "sintesi_documentale_revisionata":
            raise ValueError("Scheda senza revisione documentale")
        if not isinstance(card.get("riferimenti"), list) or not card["riferimenti"]:
            raise ValueError("Scheda senza riferimenti verificabili")
        if not card.get("verificato_il"):
            raise ValueError("Scheda senza data di verifica")
    for group in data.get("procedure_collegate", []):
        if group.get("n_riferimenti", 0) < 2 or len(group.get("atti", [])) < 2:
            raise ValueError("Collegamento procedurale senza prove sufficienti")
        for item in group["atti"]:
            if (item.get("codice"), item.get("inizio_pubblicazione")) not in live:
                raise ValueError("Collegamento su riferimento non corrente")
            if "titolo" in item or "richiedente" in item:
                raise ValueError("Dati superflui in collegamenti procedurali")
    # Il portale include quattro pagine indipendenti, incluso il laboratorio locale.
    for page in ("index.html", "controllo.html", "osservatorio.html", "laboratorio.html"):
        html = (site / page).read_text(encoding="utf-8")
        for link in ("./index.html", "./controllo.html", "./osservatorio.html", "./laboratorio.html"):
            if f'href="{link}"' not in html:
                raise ValueError(f"Navigazione mancante in {page}: {link}")
    for asset in ("assets/app.js", "assets/controllo.js",
                  "assets/osservatorio.js", "assets/osservatorio-page.js",
                  "assets/laboratorio.js"):
        if not (site / asset).exists():
            raise ValueError(f"Modulo web non presente: {asset}")
    rss = ET.parse(site / "feed.xml").getroot()
    for item in rss.findall("./channel/item"):
        if item.findtext("link") != source:
            raise ValueError("RSS contiene URL dettagliati conservabili da terzi")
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
