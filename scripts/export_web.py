"""Genera un portale corrente e un archivio storico minimale.

Lo storico persistito NON conserva titoli integrali o dati dei richiedenti.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from xml.etree import ElementTree as ET

import requests
from bs4 import BeautifulSoup

from albo_monitor.models import normalize_text
from albo_monitor.report import is_sensitive
from albo_monitor.scraper import ScraperError, parse_date, scrape_with_quality
from analisi_amministrativa import link_procedures, approved_interpretations

SOURCE = "https://comune.gualtieri.me.it/albo-pretorio"
CODE = re.compile(r"^[0-9]{1,12}(?:[/._-][0-9]{2,6})?$", re.ASCII)
MAX_ARCHIVE = 10000
MAX_DETAIL_LOOKUPS = 90
MAX_CHANGE_EVENTS = 300
CLASSIFICATIONS = {"Determinazione", "Deliberazione", "Ordinanza", "Decreto", "Bando o gara", "Avviso", "Atto amministrativo"}
CHECK_HISTORY_LIMIT = 90
RECENT_DAYS = 7
SITE_URL = "https://sasciotto.github.io/albo-monitor-gualtieri-sicamino/"
ACT_DATE = re.compile(
    r"\bdata\s+(?:(?:dell['’]\s*)?atto|di\s+adozione|di\s+emissione)\s*[:\-]?\s*"
    r"(\d{2}[/.\-]\d{2}[/.\-]\d{4}|\d{4}-\d{2}-\d{2})",
    re.IGNORECASE,
)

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


def category_for(value: str, title: str = "") -> str:
    """Riconosce PRIMA la tipologia ufficiale, senza dedurre il tipo dall'oggetto.

    L'Albo usa anche forme plurali (es. "Determine Dirigenziali", "Delibere
    di Giunta Municipale", "Ordinanze Sindacali"). La tipologia pubblicata
    prevale sempre sulle parole nel titolo, che possono citare altri atti.
    """
    typology = normalize_text(value).casefold()
    # I nomi sono quelli effettivamente presenti nella colonna Tipologia
    # dell'Albo comunale, inclusi i rispettivi singolari.
    if re.search(r"\b(?:determina|determine|determinazione|determinazioni)\b", typology):
        return "Determinazione"
    if re.search(r"\b(?:delibera|delibere|deliberazione|deliberazioni)\b", typology):
        return "Deliberazione"
    if re.search(r"\b(?:ordinanza|ordinanze)\b", typology):
        return "Ordinanza"
    if re.search(r"\b(?:decreto|decreti)\b", typology):
        return "Decreto"
    if re.search(r"\b(?:bando|bandi|gara|gare)\b", typology):
        return "Bando o gara"
    if re.search(r"\b(?:avviso|avvisi)\b", typology):
        return "Avviso"
    # Solo se la tipologia ufficiale non identifica il tipo:
    # usare un incipit formalmente esplicito, non il tema del provvedimento.
    head = normalize_text(title).casefold()[:110]
    prefix = r"^(?:n[.°]\s*\d+[\s\-:]+)?"
    if re.match(prefix + r"(?:determina|determine|determinazione|determinazioni)\b", head):
        return "Determinazione"
    if re.match(prefix + r"(?:deliberazione|deliberazioni|delibera|delibere|verbale di deliberazione)\b", head):
        return "Deliberazione"
    if re.match(prefix + r"(?:ordinanza|ordinanze)\b", head):
        return "Ordinanza"
    if re.match(prefix + r"(?:decreto|decreti)\b", head):
        return "Decreto"
    if re.match(prefix + r"(?:bando|bandi|avviso di gara)\b", head):
        return "Bando o gara"
    if re.match(prefix + r"(?:avviso pubblico|avviso|avvisi)\b", head):
        return "Avviso"
    return "Atto amministrativo"


def topic_for(value: str) -> str:
    text = normalize_text(value).lower()
    for topic, words in TOPICS:
        if any(word in text for word in words):
            return topic
    return "Attività amministrativa"



def parse_act_date(html: str) -> str | None:
    """Legge 'Data atto' dalla pagina istituzionale; non usa la data di pubblicazione."""
    text = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
    match = ACT_DATE.search(text)
    if not match:
        return None
    found = parse_date(match.group(1))
    return found.isoformat() if found else None


def valid_issue_date(value: object, today: date) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return value if parsed <= today else None


def collect_issue_dates(acts, source: str, today: date, history: list[dict]) -> dict[tuple[str, str], str]:
    """Consulta pagine di dettaglio non ancora note, con pochi accessi paralleli."""
    saved = {}
    for item in history:
        if not isinstance(item, dict):
            continue
        code = safe_code(item.get("codice", ""))
        start = item.get("inizio_pubblicazione", "")
        issued = valid_issue_date(item.get("data_emissione"), today)
        if code and isinstance(start, str) and issued:
            saved[(code, start)] = issued

    to_fetch = []
    for row in eligible(acts, source, today):
        key = (row["codice"], row["inizio_pubblicazione"])
        url = row["link_istituzionale"]
        if key not in saved and url != source and urlparse(url).path.startswith("/albo-pretorio/"):
            to_fetch.append((key, url))
    to_fetch = to_fetch[:MAX_DETAIL_LOOKUPS]

    def fetch_one(item):
        key, url = item
        try:
            r = requests.get(
                url, timeout=12, allow_redirects=False,
                headers={"User-Agent": "AlboMonitor/1.0 (+https://github.com/sasciotto/albo-monitor-gualtieri-sicamino)"},
            )
            if r.status_code != 200 or "html" not in r.headers.get("content-type", "").lower() or len(r.content) > 2_000_000:
                return key, None
            return key, valid_issue_date(parse_act_date(r.text), today)
        except requests.RequestException:
            return key, None

    with ThreadPoolExecutor(max_workers=3) as executor:
        for task in as_completed([executor.submit(fetch_one, item) for item in to_fetch]):
            key, issued = task.result()
            if issued:
                saved[key] = issued
    print(f"Date atto disponibili: {len(saved)}; pagine di dettaglio consultate: {len(to_fetch)}")
    return saved


def eligible(acts, source: str, today: date, issue_dates: dict | None = None):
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
            "data_emissione": (issue_dates or {}).get(key),
            "categoria": category_for(act.typology, title),
            "argomento": topic_for(title),
            "inizio_pubblicazione": act.start_date.isoformat(),
            "fine_pubblicazione": act.end_date.isoformat(),
            "link_istituzionale": safe_link(act.detail_url, source),
        })
    return rows


def records_for_site(acts, source: str, today: date | None = None, issue_dates: dict | None = None):
    """Solo pubblicazioni correnti con titolo originale filtrato."""
    today = today or datetime.now(ZoneInfo("Europe/Rome")).date()
    return [
        row for row in eligible(acts, source, today, issue_dates)
        if row["fine_pubblicazione"] >= today.isoformat()
    ]


def load_history(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != 1 or not isinstance(data.get("items"), list):
        raise ValueError("Formato archivio storico non valido")
    return data["items"]


def merge_history(history: list[dict], acts, source: str, today: date, issue_dates: dict | None = None) -> list[dict]:
    """Conserva esclusivamente metadati a vocabolario controllato."""
    merged = {}
    first_seen_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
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
            "categoria": entry["categoria"] if entry.get("categoria") in CLASSIFICATIONS
                else "Atto amministrativo",
            "argomento": entry.get("argomento") if entry.get("argomento") in
                {item[0] for item in TOPICS} | {"Attività amministrativa"} else "Attività amministrativa",
            "inizio_pubblicazione": start,
            "fine_pubblicazione": end,
            "link_istituzionale": source,  # Lo storico conserva soltanto la pagina generale dell'Albo.
        }
        issued = valid_issue_date(entry.get("data_emissione"), today)
        if issued:
            merged[key]["data_emissione"] = issued
        seen_at = parse_seen_at(entry.get("rilevato_il"))
        if seen_at:
            merged[key]["rilevato_il"] = seen_at.isoformat(timespec="seconds")
    for row in eligible(acts, source, today, issue_dates):
        key = (row["codice"], row["inizio_pubblicazione"])
        was_known = key in merged
        previous_issued = merged.get(key, {}).get("data_emissione")
        first_seen = merged.get(key, {}).get("rilevato_il")
        merged[key] = {k: row[k] for k in (
            "codice", "categoria", "argomento", "inizio_pubblicazione",
            "fine_pubblicazione"
        )}
        # Evita slug descrittivi persistenti nella cronologia Git.
        merged[key]["link_istituzionale"] = source
        issued = valid_issue_date(row.get("data_emissione"), today) or previous_issued
        if issued:
            merged[key]["data_emissione"] = issued
        # Non etichettare come "nuovi" gli atti gia' presenti nello storico.
        if first_seen or not was_known:
            merged[key]["rilevato_il"] = first_seen or first_seen_at
    return sorted(
        merged.values(),
        key=lambda item: (item["inizio_pubblicazione"], item["codice"]),
        reverse=True,
    )[:MAX_ARCHIVE]




def parse_seen_at(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        result = datetime.fromisoformat(value)
    except ValueError:
        return None
    return result.astimezone(timezone.utc) if result.tzinfo else None


def load_checks(path: Path) -> list[dict]:
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != 1 or not isinstance(payload.get("controlli"), list):
        raise ValueError("Formato cronologia controlli non valido")
    return payload["controlli"][:CHECK_HISTORY_LIMIT]


def recent_publications(current: list[dict], history: list[dict], now: datetime) -> list[dict]:
    cutoff = now - timedelta(days=RECENT_DAYS)
    metadata = {
        (item["codice"], item["inizio_pubblicazione"]): item
        for item in history
    }
    selected = []
    for act in current:
        record = metadata.get((act["codice"], act["inizio_pubblicazione"]), {})
        first_seen = parse_seen_at(record.get("rilevato_il"))
        if first_seen is None or not cutoff <= first_seen <= now:
            continue
        selected.append({**act, "rilevato_il": first_seen.isoformat(timespec="seconds"),
                         "categoria": record.get("categoria", "Atto amministrativo"),
                         "argomento": record.get("argomento", "Attività amministrativa")})
    return sorted(selected, key=lambda x: x["rilevato_il"], reverse=True)


def write_feed(path: Path, recent: list[dict], source: str, now: datetime) -> None:
    """RSS solo per atti correnti: senza titoli originali o nominativi."""
    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")
    for tag, value in (
        ("title", "Albo Monitor · Nuove pubblicazioni"),
        ("link", SITE_URL),
        ("description", "Nuove pubblicazioni amministrative · indice informativo indipendente"),
        ("language", "it-IT"),
        ("lastBuildDate", format_datetime(now)),
    ):
        ET.SubElement(channel, tag).text = value
    for item in recent[:50]:
        entry = ET.SubElement(channel, "item")
        ET.SubElement(entry, "title").text = f"{item['codice']} · {item['categoria']}"
        # I lettori RSS possono conservare le voci dopo la scadenza.
        ET.SubElement(entry, "link").text = source
        ET.SubElement(entry, "description").text = f"{item['categoria']} · {item['argomento']}"
        ET.SubElement(entry, "guid", {"isPermaLink": "false"}).text = (
            f"albo-monitor:{item['codice']}:{item['inizio_pubblicazione']}"
        )
        seen_at = parse_seen_at(item["rilevato_il"])
        if seen_at:
            ET.SubElement(entry, "pubDate").text = format_datetime(seen_at)
    ET.ElementTree(rss).write(path, encoding="utf-8", xml_declaration=True)


def build_checks(
    previous: list[dict], *, now: datetime, state: str,
    current_count: int, archive_count: int, new_count: int,
) -> list[dict]:
    item = {
        "timestamp_utc": now.isoformat(timespec="seconds"),
        "esito": state,
        "pubblicazioni_correnti": current_count,
        "voci_archivio": archive_count,
        "nuovi_rilevamenti": new_count if state == "ok" else 0,
    }
    valid_previous = [
        p for p in previous
        if isinstance(p, dict) and parse_seen_at(p.get("timestamp_utc")) is not None
        and p.get("esito") in ("ok", "non_disponibile")
    ]
    return ([item] + valid_previous)[:CHECK_HISTORY_LIMIT]




def load_snapshot(path: Path) -> tuple[bool, list[dict]]:
    if not path.exists():
        return False, []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("schema") != 1 or not isinstance(raw.get("items"), list):
        raise ValueError("Formato istantanea non valido")
    return bool(raw.get("inizializzato")), raw["items"]


def load_changes(path: Path) -> list[dict]:
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("schema") != 1 or not isinstance(raw.get("eventi"), list):
        raise ValueError("Formato registro variazioni non valido")
    return raw["eventi"][:MAX_CHANGE_EVENTS]


def snapshot_records(current: list[dict]) -> list[dict]:
    """La fotografia non contiene titolo, URL o nominativi."""
    return [{k: row[k] for k in ("codice", "categoria", "inizio_pubblicazione",
                                 "fine_pubblicazione")} for row in current]


def detect_changes(previous: list[dict], current: list[dict], today: date,
                   when: datetime, initialized: bool) -> list[dict]:
    """Annota le differenze fra controlli completi, senza affermare cancellazioni legali."""
    if not initialized:
        return []
    old = {(r["codice"], r["inizio_pubblicazione"]): r for r in previous}
    new = {(r["codice"], r["inizio_pubblicazione"]): r for r in current}
    seen = when.isoformat(timespec="seconds")
    events = []
    for key, row in new.items():
        prev = old.get(key)
        if prev is None:
            events.append({"evento": "nuovo", "codice": key[0],
                           "inizio_pubblicazione": key[1], "rilevato_utc": seen})
            continue
        if prev["fine_pubblicazione"] != row["fine_pubblicazione"]:
            events.append({"evento": "scadenza_modificata", "codice": key[0],
                           "inizio_pubblicazione": key[1], "rilevato_utc": seen,
                           "prima": prev["fine_pubblicazione"], "dopo": row["fine_pubblicazione"]})
        if prev["categoria"] != row["categoria"]:
            events.append({"evento": "categoria_modificata", "codice": key[0],
                           "inizio_pubblicazione": key[1], "rilevato_utc": seen,
                           "prima": prev["categoria"], "dopo": row["categoria"]})
    for key, row in old.items():
        if key not in new and row["fine_pubblicazione"] >= today.isoformat():
            events.append({"evento": "non_rilevato_prima_scadenza", "codice": key[0],
                           "inizio_pubblicazione": key[1], "rilevato_utc": seen})
    return sorted(events, key=lambda x: (x["rilevato_utc"], x["codice"]), reverse=True)


def quality_summary(acts, current: list[dict], diagnostics: dict,
                    previous_snapshot: list[dict]) -> dict:
    """Pubblica solo statistiche aggregate delle operazioni, non dati esclusi."""
    sensitive = sum(bool(is_sensitive(a)) for a in acts)
    invalid = sum(not safe_code(a.repertorio) or not normalize_text(a.title)
                  or not a.start_date or not a.end_date for a in acts if not is_sensitive(a))
    generic = sum(x["categoria"] == "Atto amministrativo" for x in current)
    anomalies = []
    if len(previous_snapshot) >= 20 and len(current) < len(previous_snapshot) * 0.65:
        anomalies.append("riduzione_significativa")
    if len(current) >= 15 and generic / len(current) > 0.65:
        anomalies.append("tipologie_generiche")
    return {
        "pagine_lette": diagnostics.get("pagine_lette", 0),
        "righe_esaminate": diagnostics.get("righe_esaminate", 0),
        "record_unici": diagnostics.get("record_unici", len(acts)),
        "date_mancanti": diagnostics.get("date_mancanti", 0),
        "righe_non_valide": diagnostics.get("record_invalidi", 0),
        "esclusi_sensibili": sensitive,
        "esclusi_non_validi": invalid,
        "tipologie_generiche": generic,
        "paginazione_completa": diagnostics.get("paginazione_completa", False),
        "anomalie": anomalies,
    }


def archive_for_site(history: list[dict], current: list[dict], today: date):
    live = {(x["codice"], x["inizio_pubblicazione"]): x for x in current}
    items = []
    for x in history:
        key = (x["codice"], x["inizio_pubblicazione"])
        # Soltanto un atto realmente rilevato come corrente riceve il link al dettaglio.
        active = live.get(key)
        items.append({
            **x,
            "link_istituzionale": active["link_istituzionale"] if active else SOURCE,
            "titolo": active["titolo"] if active else (x["categoria"] + " · " + x["argomento"]),
            "stato": "corrente" if active else "concluso",
        })
    return items


def export(
    output: Path, source: str, acts, state: str,
    history_path: Path | None = None, today: date | None = None,
    issue_dates: dict | None = None,
    checks_path: Path | None = None,
    snapshot_path: Path | None = None,
    changes_path: Path | None = None,
    diagnostics: dict | None = None,
    approved_path: Path | None = None,
) -> int:
    today = today or datetime.now(ZoneInfo("Europe/Rome")).date()
    history_path = history_path or Path("history/index.json")
    checks_path = checks_path or history_path.with_name("monitor.json")
    snapshot_path = snapshot_path or history_path.with_name("snapshot.json")
    changes_path = changes_path or history_path.with_name("changes.json")
    now = datetime.now(timezone.utc)
    approved_path = approved_path or Path("editorial/approvate.json")
    old_history = load_history(history_path)
    initialized, old_snapshot = load_snapshot(snapshot_path)
    old_changes = load_changes(changes_path)
    current = records_for_site(acts, source, today, issue_dates) if state == "ok" else []
    all_history = merge_history(old_history, acts if state == "ok" else [], source, today, issue_dates)
    if all_history != old_history:
        history_path.parent.mkdir(parents=True, exist_ok=True)
        history_path.write_text(
            json.dumps({"schema": 1, "items": all_history}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    archive = archive_for_site(all_history, current, today)
    quality = quality_summary(acts, current, diagnostics or {}, old_snapshot)
    new_events = detect_changes(old_snapshot, current, today, now, initialized) if state == "ok" else []
    changes = (new_events + old_changes)[:MAX_CHANGE_EVENTS]
    if state == "ok":
        for path, content in (
            (snapshot_path, {"schema": 1, "inizializzato": True, "items": snapshot_records(current)}),
            (changes_path, {"schema": 1, "eventi": changes}),
        ):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    old_keys = {(x.get("codice"), x.get("inizio_pubblicazione")) for x in old_history if isinstance(x, dict)}
    new_entries = sum((x["codice"], x["inizio_pubblicazione"]) not in old_keys for x in all_history)
    recent = recent_publications(current, all_history, now)
    linked_procedures = link_procedures(current, today)
    approved_cards = approved_interpretations(approved_path, current, today)
    checks = build_checks(
        load_checks(checks_path), now=now, state=state,
        current_count=len(current), archive_count=len(all_history), new_count=new_entries,
    )
    checks_path.parent.mkdir(parents=True, exist_ok=True)
    checks_path.write_text(json.dumps({"schema": 1, "controlli": checks}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    latest_success = next((x["timestamp_utc"] for x in checks if x["esito"] == "ok"), None)
    print(f"Riepilogo acquisizione: correnti={len(current)}, archivio={len(all_history)}, nuovi_rilevamenti={new_entries}, recenti={len(recent)}")
    generic = quality["tipologie_generiche"]
    percentage = (100 * generic / len(current)) if current else 0
    print(f"Verifica classificazione: specifiche={len(current) - generic}, "
          f"generiche={generic}, percentuale_generiche={percentage:.1f}%, "
          f"anomalie={','.join(quality['anomalie']) or 'nessuna'}")
    payload = {
        "progetto": "Albo Monitor",
        "stato": state,
        "aggiornato_utc": now.isoformat(timespec="seconds"),
        "pubblicazioni": current,
        "archivio": archive,
        "novita": recent,
        "procedure_collegate": linked_procedures,
        "schede_approvate": approved_cards,
        "analisi_assistita": {
            "stato": "pubblicazione_solo_dopo_verifica",
            "schede_pubblicate": len(approved_cards),
            "procedure_correlate": len(linked_procedures),
        },
        "qualita": quality,
        "variazioni": changes[:40],
        "riepilogo_variazioni": {
            "nuovi": sum(x["evento"] == "nuovo" for x in new_events),
            "modificati": sum(x["evento"] in ("categoria_modificata", "scadenza_modificata") for x in new_events),
            "non_rilevati": sum(x["evento"] == "non_rilevato_prima_scadenza" for x in new_events),
        },
        "monitoraggio": {
            "ultimo_controllo_utc": now.isoformat(timespec="seconds"),
            "ultimo_successo_utc": latest_success,
            "nuovi_ultimo_controllo": new_entries,
            "controlli": checks[:20],
        },
    }
    destination = output / "data"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "albo.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    write_feed(output / "feed.xml", recent, source, now)
    return len(current)


def main() -> int:
    parser = argparse.ArgumentParser(description="Aggiorna portale e indice storico")
    parser.add_argument("--base-url", default=os.getenv("ALBO_BASE_URL") or SOURCE)
    parser.add_argument("--max-pages", type=int, default=int(os.getenv("ALBO_MAX_PAGES") or "30"))
    parser.add_argument("--output", type=Path, default=Path("site"))
    parser.add_argument("--history", type=Path, default=Path("history/index.json"))
    parser.add_argument("--checks", type=Path, default=Path("history/monitor.json"))
    parser.add_argument("--snapshot", type=Path, default=Path("history/snapshot.json"))
    parser.add_argument("--changes", type=Path, default=Path("history/changes.json"))
    parser.add_argument("--approved", type=Path, default=Path("editorial/approvate.json"))
    args = parser.parse_args()
    if not 1 <= args.max_pages <= 30:
        parser.error("--max-pages deve essere compreso fra 1 e 30")
    url = urlparse(args.base_url)
    if url.scheme != "https" or url.hostname != urlparse(SOURCE).hostname:
        parser.error("L'URL deve appartenere all'Albo di Gualtieri Sicaminò")
    try:
        acts, diagnostics = scrape_with_quality(args.base_url, args.max_pages)
        if not acts:
            raise ScraperError("Nessun elemento rilevato")
        state = "ok"
    except ScraperError as exc:
        print(f"Acquisizione non disponibile: {type(exc).__name__}: {exc}")
        acts, diagnostics, state = [], {}, "non_disponibile"
    today = datetime.now(ZoneInfo("Europe/Rome")).date()
    issue_dates = collect_issue_dates(acts, args.base_url, today, load_history(args.history)) if state == "ok" else {}
    count = export(args.output, args.base_url, acts, state, args.history, today,
                   issue_dates, args.checks, args.snapshot, args.changes,
                   diagnostics, args.approved)
    print(f"Stato: {state}; atti correnti: {count}")
    # Non far apparire "verde" un workflow che non ha acquisito l'Albo.
    return 0 if state == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
