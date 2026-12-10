"""Documents officiels déjà collectés chaque nuit, rendus cherchables dans l'espace « officiel » du moteur (2026-12-10,
accord de l'auteur à 19 h 46). Jusqu'ici, seuls les dépôts SEC y entraient ; le reste servait à la carte et au bot sans
être visible sur la page de recherche. Aucune nouvelle collecte : on relit les registres existants.

- Federal Register, documents en inspection publique (registre/federal-register.jsonl) ;
- Congrès américain, auditions et réunions de commissions (registre/congres-reunions.jsonl) ;
- tribunaux américains suivis, CourtListener (registre/tribunaux-dossiers.jsonl) ;
- Conseil de l'UE, réunions (registre/calendrier-consilium.csv) ;
- calendrier électoral, Wikidata (registre/elections.csv).
Les nominations du Congrès ne sont pas reprises : leur description est le plus souvent vide.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

REG = Path("registre")


def _jsonl(f: Path) -> list[dict]:
    try:
        return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, ValueError):
        return []


def _csv(f: Path) -> list[dict]:
    try:
        return list(csv.DictReader(f.open(encoding="utf-8")))
    except OSError:
        return []


def congres_numero(jour: str) -> int:
    """119e Congrès : 2025-2026 ; un Congrès dure deux ans à partir des années impaires."""
    an = int(jour[:4])
    return (an - 1789) // 2 + 1


def documents(reg: Path = REG) -> list[dict]:
    out = []
    for x in _jsonl(reg / "federal-register.jsonl"):
        if x.get("numero") and x.get("titre"):
            ag = ", ".join(a for a in (x.get("agences") or []) if isinstance(a, str))
            out.append({"lien": f"https://www.federalregister.gov/d/{x['numero']}",
                        "titre": f"{' '.join(x['titre'].split())} ({x.get('type', '')}{' — ' + ag if ag else ''})",
                        "date": x.get("publication_prevue") or x.get("depose_le"), "source": "Federal Register",
                        "genre": "officiel"})
    for x in _jsonl(reg / "congres-reunions.jsonl"):
        if x.get("id") and x.get("titre") and x.get("date"):
            ch = "senate" if (x.get("chambre") or "").lower().startswith("sen") else "house"
            com = ", ".join(a for a in (x.get("commissions") or []) if isinstance(a, str))
            out.append({"lien": f"https://www.congress.gov/event/{congres_numero(x['date'])}th-congress/{ch}-event/{x['id']}",
                        "titre": f"{' '.join(x['titre'].split())} ({x.get('chambre', '')}{' — ' + com if com else ''}"
                                 f"{', ' + x['etat'] if x.get('etat') else ''})",
                        "date": x["date"], "source": "Congrès américain", "genre": "officiel"})
    for x in _jsonl(reg / "tribunaux-dossiers.jsonl"):
        if x.get("id") and x.get("affaire"):
            jours = [d for d in (x.get("plaidoirie"), (x.get("maj") or "")[:10], x.get("depot")) if d]
            out.append({"lien": f"https://www.courtlistener.com/docket/{x['id']}/",
                        "titre": f"{x['affaire']} ({x.get('tribunal', '')}, n° {x.get('numero', '?')}"
                                 f"{', plaidoirie ' + x['plaidoirie'] if x.get('plaidoirie') else ''})",
                        "date": max(jours) if jours else None, "source": "Tribunaux américains (CourtListener)",
                        "genre": "officiel"})
    for x in _csv(reg / "calendrier-consilium.csv"):
        if x.get("page") and x.get("reunion"):
            out.append({"lien": x["page"], "titre": f"{x['reunion']} (Conseil de l'UE, {x.get('date', '')})",
                        "date": x.get("date"), "source": "Conseil de l'UE", "genre": "officiel"})
    for x in _csv(reg / "elections.csv"):
        if x.get("qid") and x.get("nom"):
            out.append({"lien": f"https://www.wikidata.org/wiki/{x['qid']}",
                        "titre": f"{x['nom']} ({x.get('pays', '')}, {x.get('date', '')})",
                        "date": x.get("date"), "source": "Calendrier électoral (Wikidata)", "genre": "officiel"})
    return out
