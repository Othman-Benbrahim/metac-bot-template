"""Keenable en ombre (preenregistrements/keenable-ombre.md, 2026-11-30). Aucun effet sur la prévision postée.

Une requête par question binaire, titre brut, publiés avant la veille ; on garde titre, adresse, domaine et dates,
jamais le texte des extraits.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse

import httpx

BASE = "https://api.keenable.ai/v1/search"
TITRE_APP = "alphabet-bot"
N = 10
DELAI = 20.0


def requete(titre: str, jour: str) -> tuple[str, dict, dict]:
    """(adresse, en-têtes, corps) : avec clé le point privé, sinon le point public nommé."""
    veille = (date.fromisoformat(jour) - timedelta(days=1)).isoformat()
    corps = {"query": (titre or "")[:400], "published_before": veille, "max_results": N, "mode": "pro"}
    cle = os.environ.get("KEENABLE_API_KEY", "").strip()
    if cle:
        return BASE, {"X-API-Key": cle, "Content-Type": "application/json"}, corps
    return BASE + "/public", {"X-Keenable-Title": TITRE_APP, "Content-Type": "application/json"}, corps


def resultats(corps: dict) -> list[dict]:
    out = []
    for r in corps.get("results") or []:
        u = r.get("url") or ""
        out.append({"titre": (r.get("title") or "")[:200], "url": u, "domaine": urlparse(u).netloc.lower().removeprefix("www."),
                    "publie": (r.get("published_at") or "")[:10] or None, "indexe": (r.get("acquired_at") or "")[:10] or None})
    return out


def chercher(titre: str, jour: str, client: httpx.Client | None = None) -> dict:
    """{"resultats": [...]} ou {"erreur": "..."} ; ne lève jamais."""
    try:
        url, entetes, corps = requete(titre, jour)
        c = client or httpx.Client(timeout=DELAI)
        try:
            r = c.post(url, headers=entetes, json=corps)
        finally:
            if client is None:
                c.close()
        if r.status_code != 200:
            return {"erreur": f"HTTP {r.status_code}"}
        return {"resultats": resultats(r.json()), "point": "prive" if "X-API-Key" in entetes else "public"}
    except Exception as e:
        return {"erreur": type(e).__name__}


def consigner(dossier, question_id: str, url: str, titre: str, client: httpx.Client | None = None) -> dict:
    jour = datetime.now(timezone.utc).date().isoformat()
    r = chercher(titre, jour, client)
    ligne = {"question_id": str(question_id), "url": url, "titre": (titre or "")[:200], "jour": jour, **r}
    with open(dossier / "keenable-ombre.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    return ligne
