"""Esporta il minimo necessario per GitHub Pages, senza database o allegati."""
from __future__ import annotations

import argparse
import json
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from albo_monitor.report import is_sensitive
from albo_monitor.scraper import ScraperError, scrape_pages

SOURCE = "https://comune.gualtieri.me.it/albo-pretorio"
CODE = re.compile(r"^[0-9]{1,12}(?:[/._-][0-9]{2,6})?$", re.ASCII)


def safe_code(value: str) -> str:
    value = (value or "").strip()
    return value if CODE.fullmatch(value) else ""


def safe_link(url: str, source: str) -> str:
    link, official = urlparse(url or ""), urlparse(source)
    if (link.scheme == "https" and link.hostname == official.hostname
            and not link.username and not link.password and link.port in (None, 443)):
        return url
    return source


def records_for_site(acts, source: str, approved: dict[str, str], today: date | None = None):
    today = today or date.today()
    rows, seen = [], set()
    for act in acts:
        if is_sensitive(act) or not act.start_date or not act.end_date:
            continue
        if not (act.start_date <= today <= act.end_date):
            continue
        code = safe_code(act.repertorio)
        if not code or code in seen:
            continue
        seen.add(code)
        title = (act.title or "").strip()
        visible_title = title if title and approved.get(code) == title else "Pubblicazione amministrativa"
        rows.append({"titolo": visible_title, "codice": code,
                     "link_istituzionale": safe_link(act.detail_url, source)})
    return rows


def export(output: Path, source: str, approved: dict[str, str], acts, state: str) -> int:
    rows = records_for_site(acts, source, approved) if state == "ok" else []
    data = {
        "progetto": "Albo Monitor",
        "stato": state,
        "aggiornato_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pubblicazioni": rows,
    }
    target = output / "data"
    target.mkdir(parents=True, exist_ok=True)
    (target / "albo.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (target / "albo.csv").unlink(missing_ok=True)
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepara i dati minimi del sito")
    parser.add_argument("--base-url", default=os.getenv("ALBO_BASE_URL") or SOURCE)
    parser.add_argument("--max-pages", type=int, default=int(os.getenv("ALBO_MAX_PAGES") or "5"))
    parser.add_argument("--output", type=Path, default=Path("site"))
    parser.add_argument("--approved-titles", type=Path, default=Path("scripts/titoli-approvati.json"))
    args = parser.parse_args()

    if not (1 <= args.max_pages <= 30):
        parser.error("Il numero di pagine deve essere compreso fra 1 e 30")
    source = urlparse(args.base_url)
    if source.scheme != "https" or source.hostname != urlparse(SOURCE).hostname:
        parser.error("Questo portale pubblica solo riferimenti all'Albo di Gualtieri Sicaminò")
    approved = json.loads(args.approved_titles.read_text(encoding="utf-8"))["titoli_approvati"]
    if not isinstance(approved, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in approved.items()):
        raise ValueError("La lista titoli_approvati deve contenere solo coppie codice/titolo")

    try:
        acts = scrape_pages(args.base_url, args.max_pages)
        if not acts:
            raise ScraperError("Elenco vuoto")
        state = "ok"
    except ScraperError:
        acts, state = [], "non_disponibile"
        print("Acquisizione non disponibile: pubblicato un elenco vuoto, senza dati pregressi.")
    total = export(args.output, args.base_url, approved, acts, state)
    print(f"Portale: stato={state}; pubblicazioni esposte={total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
