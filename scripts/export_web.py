"""Genera un portale corrente e un archivio storico minimale.

Lo storico persistito NON conserva titoli integrali o dati dei richiedenti.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from albo_monitor.models import normalize_text
from albo_monitor.report import is_sensitive
from albo_monitor.scraper import ScraperError, scrape_pages

SOURCE = "https://comune.gualtieri.me.it/albo-pretorio"
CODE = re.compile(r"^[0-9]{1,12}(?:[/._-][0-9]{2,6})?$", re.ASCII)
MAX_ARCHIVE = 10000

TOPICS = (
    ("Viabilità e trasporti", ("strad", "viabil", "traffico", "trasport")),
    ("Lavori pubblici", ("lavori pubblici", "manutenzion", "cantiere", "infrastruttur")),
    ("Bilancio e tributi", ("bilancio", "tribut", "imposta", "tari", "imu")),
    ("Gare e affidamenti", ("affidament", "gara", "appalt", "cig ")),
    ("Urbanistica", ("urbanistic", "ediliz", "piano regolatore")),
    ("Ambiente", ("ambient", "rifiut", "raccolta differenziata", "verde pubblico")),
    ("Servizi pubblici", ("illuminazione", "servizio pubblico", "impianti")),
)


def safe_code(value: str) -> str:
    value = (value or "").strip()
    return value if CODE.fullmatch(value) else ""


def safe_link(url: str, source: str) -> str:
    link, official = urlparse(url or ""), urlparse(source)
    if (
        link.scheme == "https"
        and link.hostname == official.hostname
        and not link.username and not link.password
        and link.port in (None, 443)
    ):
        return url
    return source


def category_for(value: str) -> str:
    text = normalize_text(value).lower()
    if "determina" in text:
        return "Determinazione"
    if "delib" in text:
        return "Deliberazione"
    if "ordinanza" in text:
        return "Ordinanza"
    if "bando" in text or "gara" in text:
        return "Bando o gara"
    if "avviso" in text:
        return "Avviso"
    return "Atto amministrativo"


def topic_for(value: str) -> str:
    text = normalize_text(value).lower()
    for topic, words in TOPICS:
        if any(word in text for word in words):
            return topic
    return "Attività amministrativa"


def eligible(acts, source: str, today: date):
    rows, seen = [], set()
    ordered = sorted(
        acts,
        key=lambda act: (act.start_date or date.min, act.repertorio),
        reverse=True,
    )
    for act in ordered:
        if is_sensitive(act) or not act.start_date or not act.end_date:
            continue
        if act.start_date > today or act.start_date > act.end_date:
            continue
        code = safe_code(act.repertorio)
        title = normalize_text(act.title)
        if not code or not title:
            continue
        key = (code, act.start_date.isoformat())
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "codice": code,
            "titolo": title,
            "categoria": category_for(act.typology),
            "argomento": topic_for(title),
            "inizio_pubblicazione": act.start_date.isoformat(),
            "fine_pubblicazione": act.end_date.isoformat(),
            "link_istituzionale": safe_link(act.detail_url, source),
        })
    return rows


def records_for_site(acts, source: str, today: date | None = None):
    """Solo pubblicazioni correnti con titolo originale filtrato."""
    today = today or datetime.now(ZoneInfo("Europe/Rome")).date()
    return [
        {k: v for k, v in row.items() if k not in {"categoria", "argomento"}}
        for row in eligible(acts, source, today)
        if row["fine_pubblicazione"] >= today.isoformat()
    ]


def load_history(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != 1 or not isinstance(data.get("items"), list):
        raise ValueError("Formato archivio storico non valido")
    return data["items"]


def merge_history(history: list[dict], acts, source: str, today: date) -> list[dict]:
    """Conserva esclusivamente metadati a vocabolario controllato."""
    merged = {}
    for entry in history:
        if not isinstance(entry, dict):
            continue
        code = safe_code(entry.get("codice", ""))
        start, end = entry.get("inizio_pubblicazione"), entry.get("fine_pubblicazione")
        if not code or not isinstance(start, str) or not isinstance(end, str):
            continue
        try:
            if date.fromisoformat(start) > date.fromisoformat(end):
                continue
        except ValueError:
            continue
        key = (code, start)
        merged[key] = {
            "codice": code,
            "categoria": category_for(entry.get("categoria", "")) if entry.get("categoria") not in
                {"Determinazione", "Deliberazione", "Ordinanza", "Bando o gara", "Avviso", "Atto amministrativo"}
                else entry["categoria"],
            "argomento": entry.get("argomento") if entry.get("argomento") in
                {item[0] for item in TOPICS} | {"Attività amministrativa"} else "Attività amministrativa",
            "inizio_pubblicazione": start,
            "fine_pubblicazione": end,
            "link_istituzionale": safe_link(entry.get("link_istituzionale", ""), source),
        }
    for row in eligible(acts, source, today):
        key = (row["codice"], row["inizio_pubblicazione"])
        merged[key] = {k: row[k] for k in (
            "codice", "categoria", "argomento", "inizio_pubblicazione",
            "fine_pubblicazione", "link_istituzionale"
        )}
    return sorted(
        merged.values(),
        key=lambda item: (item["inizio_pubblicazione"], item["codice"]),
        reverse=True,
    )[:MAX_ARCHIVE]


def archive_for_site(history: list[dict], current: list[dict], today: date):
    live = {(x["codice"], x["inizio_pubblicazione"]): x["titolo"] for x in current}
    items = []
    for x in history:
        key = (x["codice"], x["inizio_pubblicazione"])
        is_current = x["inizio_pubblicazione"] <= today.isoformat() <= x["fine_pubblicazione"]
        title = live.get(key) if is_current else None
        items.append({
            **x,
            "titolo": title or (x["categoria"] + " · " + x["argomento"]),
            "stato": "corrente" if is_current else "concluso",
        })
    return items


def export(
    output: Path, source: str, acts, state: str,
    history_path: Path | None = None, today: date | None = None,
) -> int:
    today = today or datetime.now(ZoneInfo("Europe/Rome")).date()
    history_path = history_path or Path("history/index.json")
    old_history = load_history(history_path)
    current = records_for_site(acts, source, today) if state == "ok" else []
    all_history = merge_history(old_history, acts if state == "ok" else [], source, today)
    if all_history != old_history:
        history_path.parent.mkdir(parents=True, exist_ok=True)
        history_path.write_text(
            json.dumps({"schema": 1, "items": all_history}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    archive = archive_for_site(all_history, current, today)
    payload = {
        "progetto": "Albo Monitor",
        "stato": state,
        "aggiornato_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pubblicazioni": current,
        "archivio": archive,
    }
    destination = output / "data"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "albo.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return len(current)


def main() -> int:
    parser = argparse.ArgumentParser(description="Aggiorna portale e indice storico")
    parser.add_argument("--base-url", default=os.getenv("ALBO_BASE_URL") or SOURCE)
    parser.add_argument("--max-pages", type=int, default=int(os.getenv("ALBO_MAX_PAGES") or "5"))
    parser.add_argument("--output", type=Path, default=Path("site"))
    parser.add_argument("--history", type=Path, default=Path("history/index.json"))
    args = parser.parse_args()
    if not 1 <= args.max_pages <= 30:
        parser.error("--max-pages deve essere compreso fra 1 e 30")
    url = urlparse(args.base_url)
    if url.scheme != "https" or url.hostname != urlparse(SOURCE).hostname:
        parser.error("L'URL deve appartenere all'Albo di Gualtieri Sicaminò")
    try:
        acts = scrape_pages(args.base_url, args.max_pages)
        if not acts:
            raise ScraperError("Nessun elemento rilevato")
        state = "ok"
    except ScraperError as exc:
        print(f"Acquisizione non disponibile: {type(exc).__name__}")
        acts, state = [], "non_disponibile"
    count = export(args.output, args.base_url, acts, state, args.history)
    print(f"Stato: {state}; atti correnti: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
