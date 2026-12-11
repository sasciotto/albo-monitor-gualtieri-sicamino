"""Analisi strutturata di soli metadati degli atti correnti di Albo Monitor.

Nessun servizio esterno, accesso ad allegati o conservazione di titoli scaduti.
I collegamenti fra atti sono creati soltanto con identificativi CUP/CIG espliciti.
Le spiegazioni documentali pubblicate richiedono approvazione editoriale.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

CODE = re.compile(r"^[0-9]{1,12}(?:[/._-][0-9]{2,6})?$")
IDENT = re.compile(r"\b(CIG|CUP)\s*[:#\-]?\s*([A-Z0-9]{10}|[A-Z0-9]{15})\b", re.I)
CF = re.compile(r"\b[A-Z]{6}\d{2}[A-EHLMPRST]\d{2}[A-Z]\d{3}[A-Z]\b", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Z]{2,}", re.I)
IBAN = re.compile(r"\bIT\d{2}[A-Z]\d{10}[A-Z0-9]{12}\b", re.I)
PHONE = re.compile(r"(?:\+39[\s.-]?)?(?:\b3\d{2}[\s.-]?\d{6,7}\b|\b0\d{2,4}[\s.-]?\d{5,8}\b)")
KNOWN_KINDS = {"Determinazione", "Deliberazione", "Decreto", "Ordinanza", "Avviso",
               "Bando o gara", "Atto amministrativo"}
MAX_PROCEDURES = 25
MAX_EDITORIAL = 25

PHASES = (
    (re.compile(r"\b(?:progettazione|progetto(?:\s+esecutivo)?|approvazione progetto)\b",re.I),
     "Progettazione richiamata"),
    (re.compile(r"\b(?:determina(?:zione)? a contrarre|affidamento|aggiudicazione|appalto)\b", re.I),
     "Affidamento richiamato"),
    (re.compile(r"\b(?:consegna dei lavori|verbale di consegna)\b", re.I),
     "Consegna richiamata"),
    (re.compile(r"\b(?:stato di avanzamento|SAL)\b", re.I),
     "Avanzamento richiamato"),
    (re.compile(r"\b(?:ultimazione dei lavori|fine lavori|collaudo)\b", re.I),
     "Conclusione o collaudo richiamati"),
    (re.compile(r"\b(?:liquidazione|mandato di pagamento)\b", re.I),
     "Fase contabile richiamata"),
)


def official_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return (parsed.scheme == "https" and parsed.hostname == "comune.gualtieri.me.it"
            and parsed.username is None and parsed.password is None
            and parsed.port in (None, 443) and bool(parsed.path))


def identifying_codes(title: str) -> set[str]:
    result = set()
    for match in IDENT.finditer(title.upper()):
        kind, token = match.groups()
        if len(token) == (10 if kind == "CIG" else 15):
            result.add(f"{kind}:{token}")
    return result


def phase_hint(title: str) -> str:
    for pattern, label in PHASES:
        if pattern.search(title):
            return label
    return "Fase non determinabile dal titolo"


def link_procedures(current: list[dict], today: date) -> list[dict]:
    """Raggruppa soltanto atti correnti che condividono un identificativo esplicito."""
    groups = defaultdict(dict)
    for act in current:
        if not isinstance(act, dict):
            continue
        if not CODE.fullmatch(str(act.get("codice", ""))) or not official_url(act.get("link_istituzionale")):
            continue
        start, end = act.get("inizio_pubblicazione"), act.get("fine_pubblicazione")
        try:
            if date.fromisoformat(start) > today or date.fromisoformat(end) < today:
                continue
        except (ValueError, TypeError):
            continue
        for token in identifying_codes(str(act.get("titolo", ""))):
            key = (act["codice"], start)
            groups[token][key] = {
                "codice": act["codice"],
                "inizio_pubblicazione": start,
                "data_emissione": act.get("data_emissione") or None,
                "fase_richiamata": phase_hint(str(act.get("titolo", ""))),
                "fonte": act["link_istituzionale"],
            }
    output = []
    for token, members in groups.items():
        if len(members) < 2:
            continue
        records = sorted(members.values(), key=lambda a: (a["inizio_pubblicazione"], a["codice"]))
        output.append({
            "identificativo": token,
            "n_riferimenti": len(records),
            "atti": records,
            "avvertenza": ("Riferimenti con lo stesso identificativo dichiarato nel titolo. "
                           "Le fasi sono ipotesi lessicali, non conferme di avvio o fine dei lavori."),
        })
    return sorted(output, key=lambda x: (-x["n_riferimenti"], x["identificativo"]))[:MAX_PROCEDURES]


def _plain_public_text(value: object, max_len: int) -> bool:
    return (isinstance(value, str) and 15 <= len(value.strip()) <= max_len
            and not any(p.search(value) for p in (EMAIL, CF, IBAN, PHONE))
            and not any(c in value for c in "<>{}") and "\n" not in value)


def approved_interpretations(path: Path, current: list[dict], today: date) -> list[dict]:
    """Pubblica solo schede deliberate, valide per atti ancora correnti."""
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("schema") != 1 or not isinstance(raw.get("schede"), list):
        raise ValueError("Registro di schede approvate non valido")
    live = {(x["codice"], x["inizio_pubblicazione"]): x for x in current}
    result = []
    keys = set()
    for entry in raw["schede"]:
        if not isinstance(entry, dict):
            raise ValueError("Scheda editoriale non valida")
        if entry.get("stato") != "approvato":
            continue
        key = (entry.get("codice"), entry.get("inizio_pubblicazione"))
        if key in keys:
            raise ValueError("Doppia scheda approvata per lo stesso atto")
        keys.add(key)
        act = live.get(key)
        if not act:
            continue
        try:
            if date.fromisoformat(act["fine_pubblicazione"]) < today:
                continue
        except ValueError:
            continue
        if entry.get("fonte") != act["link_istituzionale"] or not official_url(entry.get("fonte")):
            raise ValueError("Scheda senza corrispondenza con la fonte ufficiale")
        if entry.get("verifica_documentale") is not True:
            raise ValueError("Scheda senza revisione documentale")
        fields = {"spiegazione": 700, "cosa_emerge": 900, "cosa_non_si_sa": 500}
        if not all(_plain_public_text(entry.get(name), limit) for name, limit in fields.items()):
            raise ValueError("Contenuto editoriale non idoneo alla diffusione")
        approved = entry.get("approvato_il")
        review = entry.get("revisione")
        if not isinstance(review, dict) or review.get("privacy_verificata") is not True:
            raise ValueError("Revisione editoriale e privacy obbligatoria")
        reviewer = review.get("revisore_id")
        if not isinstance(reviewer, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{2,30}", reviewer):
            raise ValueError("Identificativo interno del revisore non valido")
        references = entry.get("riferimenti")
        if (not isinstance(references, list) or not 1 <= len(references) <= 5 or
                not all(_plain_public_text(ref, 120) for ref in references)):
            raise ValueError("Riferimenti puntuali al documento obbligatori")
        try:
            approved_day = date.fromisoformat(approved)
            reviewed_day = date.fromisoformat(review.get("verificato_il"))
            if not reviewed_day <= approved_day <= today:
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError("Data di revisione o approvazione non valida") from None
        result.append({
            "codice": key[0], "inizio_pubblicazione": key[1],
            **{name: entry[name].strip() for name in fields},
            "fonte": entry["fonte"],
            "approvato_il": approved,
            "verificato_il": review["verificato_il"],
            "riferimenti": [s.strip() for s in references],
            "stato": "approvato",
            "metodo": "sintesi_documentale_revisionata",
        })
    return result[:MAX_EDITORIAL]
