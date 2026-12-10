"""Controllo di riserva GitHub Pages senza servizi o token esterni.

Se l'ultima acquisizione riuscita è troppo vecchia e non esistono esecuzioni
recenti, richiede workflow_dispatch. Anche questo controllo usa GitHub Actions:
non garantisce un orario di aggiornamento certo.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MAX_AGE = timedelta(hours=14)
COOLDOWN = timedelta(hours=3)
RUNNING_GRACE = timedelta(hours=2)
WORKFLOW = "publish-pages.yml"


def parsed_at(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except ValueError:
        return None


def should_dispatch(runs: list[dict], now: datetime) -> tuple[bool, str]:
    """Evita riavvii inutili e tempeste di dispatch."""
    if now.tzinfo is None:
        raise ValueError("now richiede un fuso orario")
    for run in runs:
        when = parsed_at(run.get("created_at"))
        if when is None or when > now + timedelta(minutes=5):
            continue
        age = now - when
        if run.get("status") in ("queued", "in_progress", "waiting", "pending") and age < RUNNING_GRACE:
            return False, "Un controllo e' gia' attivo"
        if age < COOLDOWN:
            return False, "Un controllo e' stato avviato di recente"
    successes = [
        parsed_at(run.get("updated_at") or run.get("created_at"))
        for run in runs
        if run.get("status") == "completed" and run.get("conclusion") == "success"
    ]
    latest = max((x for x in successes if x and x <= now), default=None)
    if latest and now - latest < MAX_AGE:
        return False, "Ultimo controllo riuscito entro le 14 ore"
    return True, "Nessun controllo riuscito recente: richiesta di recupero"


def call_github(method: str, url: str, token: str, payload: dict | None = None):
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        url, data=body, method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "AlboMonitor-Watchdog/1.0",
            **({"Content-Type": "application/json"} if body else {}),
        },
    )
    try:
        with urlopen(request, timeout=15) as result:
            content = result.read()
            return json.loads(content) if content else None
    except (HTTPError, URLError) as exc:
        raise RuntimeError(f"GitHub API non disponibile ({type(exc).__name__})") from exc


def main():
    repository = os.getenv("GITHUB_REPOSITORY", "")
    token = os.getenv("GH_TOKEN", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) or not token:
        raise SystemExit("Repository o token GitHub non disponibile")
    base = f"https://api.github.com/repos/{repository}/actions/workflows/{WORKFLOW}"
    payload = call_github("GET", base + "/runs?per_page=50", token)
    runs = payload.get("workflow_runs", [])
    needed, reason = should_dispatch(runs, datetime.now(timezone.utc))
    print("Watchdog Albo Monitor:", reason)
    if needed:
        call_github("POST", base + "/dispatches", token, {"ref": "main"})
        print("Richiesta workflow_dispatch inviata")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
