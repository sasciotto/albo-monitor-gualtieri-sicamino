from __future__ import annotations

from datetime import date, datetime
from hashlib import sha256
from typing import Iterable
from urllib.parse import urlencode, urljoin, urlparse, parse_qsl, urlunparse

import requests
from bs4 import BeautifulSoup

from .models import Act, normalize_text


class ScraperError(RuntimeError):
    """Errore durante la lettura dell'albo."""


def page_url(base_url: str, page: int) -> str:
    """Costruisce l'URL paginato mantenendo eventuali query string esistenti."""
    parsed = urlparse(base_url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query["page"] = str(page)
    return urlunparse(parsed._replace(query=urlencode(query)))


def fetch_html(url: str, timeout: int = 25) -> str:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; AlboMonitor/1.0; "
            "+https://github.com/)"
        )
    }
    try:
        response = requests.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise ScraperError(f"Impossibile leggere {url}: {exc}") from exc
    return response.text


def parse_date(value: str | None) -> date | None:
    text = normalize_text(value)
    if not text or text in {"-", "--"}:
        return None

    # Alcune pagine possono includere ora o testo aggiuntivo: teniamo il primo token.
    token = text.split()[0]
    formats = ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y"]
    for fmt in formats:
        try:
            return datetime.strptime(token, fmt).date()
        except ValueError:
            continue
    return None


def _header_key(value: str) -> str | None:
    text = normalize_text(value).casefold().replace("à", "a").replace("ì", "i").replace("ò", "o")
    if any(w in text for w in ("repertorio", "numero", "n. atto", "n°")):
        return "code"
    if any(w in text for w in ("oggetto", "titolo", "descrizione")):
        return "title"
    if any(w in text for w in ("tipologia", "tipo atto", "tipo documento")):
        return "kind"
    if any(w in text for w in ("richiedente", "proponente", "ufficio")):
        return "requester"
    if any(w in text for w in ("inizio", "dal ", "data pubblicazione")) and "fine" not in text:
        return "start"
    if any(w in text for w in ("fine", "scadenza", "termine")):
        return "end"
    return None


def parse_listing_with_quality(html: str, source_url: str) -> tuple[list[Act], dict]:
    """Analizza l'HTML conservando le colonne vuote e interpretando le intestazioni."""
    soup = BeautifulSoup(html, "html.parser")
    acts: list[Act] = []
    metrics = {"righe": 0, "date_mancanti": 0, "record_invalidi": 0}
    tables = soup.select("table")
    for table in tables:
        header = table.select_one("thead tr")
        if header is None:
            header = next((r for r in table.select("tr") if r.select_one("th")), None)
        positions = {}
        if header is not None:
            headings = header.find_all(["th", "td"], recursive=False)
            positions = {key: i for i, cell in enumerate(headings)
                         if (key := _header_key(cell.get_text(" ", strip=True))) is not None}
        if positions and not {"code", "title", "start", "end"} <= set(positions):
            raise ScraperError("Intestazioni dell'Albo modificate o incomplete")
        if not positions:
            positions = {"code": 0, "title": 1, "kind": 2, "requester": 3, "start": 4, "end": 5}

        rows = table.select("tbody tr") or table.select("tr")
        for row in rows:
            if row is header:
                continue
            cells = row.find_all(["td", "th"], recursive=False)
            if not cells or not row.find("td"):
                continue
            texts = [normalize_text(cell.get_text(" ", strip=True)) for cell in cells]
            metrics["righe"] += 1
            def col(key):
                i = positions.get(key)
                return texts[i] if i is not None and i < len(texts) else ""
            repertorio, title = col("code"), col("title")
            if not repertorio or not title:
                metrics["record_invalidi"] += 1
                continue
            start, end = parse_date(col("start")), parse_date(col("end"))
            if start is None or end is None or start > end:
                metrics["date_mancanti"] += 1
            # Collega solo l'ancora nella colonna del titolo, se presente.
            title_idx = positions.get("title", 1)
            title_cell = cells[title_idx] if title_idx < len(cells) else row
            link_tag = title_cell.find("a", href=True) or row.find("a", href=True)
            detail_url = urljoin(source_url, link_tag["href"]) if link_tag else ""
            raw = "|".join(texts + [detail_url])
            acts.append(Act(
                repertorio=repertorio, title=title, typology=col("kind"),
                requester=col("requester"), start_date=start, end_date=end,
                detail_url=detail_url, source_url=source_url,
                content_hash=sha256(raw.encode("utf-8")).hexdigest(),
            ))
    return acts, metrics


def parse_listing_html(html: str, source_url: str) -> list[Act]:
    """Interfaccia retrocompatibile per il lettore dell'Albo."""
    return parse_listing_with_quality(html, source_url)[0]


def scrape_with_quality(base_url: str, max_pages: int = 30) -> tuple[list[Act], dict]:
    """Legge tutte le pagine fino al termine verificabile o segnala l'incompletezza."""
    if max_pages < 2:
        raise ScraperError("Per verificare la fine dell'elenco occorrono almeno due pagine")
    found: dict[str, Act] = {}
    diagnostics = {"pagine_lette": 0, "righe_esaminate": 0, "date_mancanti": 0,
                   "record_invalidi": 0, "paginazione_completa": False}
    for page in range(1, max_pages + 1):
        current_url = page_url(base_url, page)
        acts, metric = parse_listing_with_quality(fetch_html(current_url), current_url)
        diagnostics["pagine_lette"] += 1
        diagnostics["righe_esaminate"] += metric["righe"]
        diagnostics["date_mancanti"] += metric["date_mancanti"]
        diagnostics["record_invalidi"] += metric["record_invalidi"]
        if not acts:
            if page == 1 or metric["righe"] > 0:
                raise ScraperError("Prima pagina vuota oppure righe non leggibili")
            diagnostics["paginazione_completa"] = True
            break
        before = len(found)
        for act in acts:
            found.setdefault(act.stable_id, act)
        if len(found) == before and page > 1:
            # Sito che ripete l'ultima pagina: consideriamo conclusa la scansione.
            diagnostics["paginazione_completa"] = True
            break
    if not diagnostics["paginazione_completa"]:
        raise ScraperError(f"Elenco forse incompleto: limite di {max_pages} pagine raggiunto")
    if diagnostics["date_mancanti"] > max(3, diagnostics["righe_esaminate"] // 5):
        raise ScraperError("Troppe date non leggibili nell'Albo")
    diagnostics["record_unici"] = len(found)
    return list(found.values()), diagnostics


def scrape_pages(base_url: str, max_pages: int = 5) -> list[Act]:
    """Interfaccia retrocompatibile per gli altri usi del progetto."""
    return scrape_with_quality(base_url, max_pages)[0]


def filter_since(acts: Iterable[Act], since: date) -> list[Act]:
    """Tiene gli atti con data inizio dal giorno indicato in poi.

    Se la data non è disponibile, l'atto viene mantenuto: è meglio segnalarlo
    che perderlo silenziosamente.
    """
    result = [act for act in acts if act.start_date is None or act.start_date >= since]
    return sorted(result, key=lambda act: (act.start_date or date.min, act.repertorio), reverse=True)
