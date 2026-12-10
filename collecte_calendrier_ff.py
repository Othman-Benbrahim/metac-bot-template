"""Calendriers économiques de Forex Factory et de ses sites jumeaux (accord de l'auteur, 2026-12-10, 21 h 50 et 21 h 52).

Forex Factory publie l'export de son calendrier de la semaine sur nfs.faireconomy.media (JSON, CSV, XML, iCal), lien
relevé sur https://www.forexfactory.com/calendar le 2026-12-10. Les sites jumeaux (Metals Mine, Energy Exchange,
Crypto Craft) appartiennent au même groupe (Fair Economy) ; leurs exports ne sont PAS vérifiés : on essaie les adresses
du même modèle et on note ce qui répond. Rien n'est supposé : une adresse qui ne répond pas est consignée comme telle.

On garde, pour chaque événement : site, date et heure, pays ou monnaie, intitulé, impact attendu (fort, moyen, faible,
non économique), chiffre précédent et chiffre publié s'il existe. On NE garde PAS la colonne « forecast » (prévision des
économistes : une prévision de foule, exclue comme entrée du bot). robots.txt respecté.

Passages : lundi matin (la semaine qui vient) et samedi soir (chiffres publiés de la semaine).

    uv run python collecte_calendrier_ff.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

import politesse

SORTIE = Path("registre") / "calendrier-faireconomy.jsonl"
BASE = "https://nfs.faireconomy.media"
SITES = {"forexfactory": "ff", "metalsmine": "mm", "energyexch": "ee", "cryptocraft": "cc"}
SEMAINES = ("thisweek", "nextweek")
GARDES = ("title", "country", "date", "impact", "previous", "actual")


def adresses() -> list[tuple[str, str, str]]:
    return [(site, sem, f"{BASE}/{p}_calendar_{sem}.json") for site, p in SITES.items() for sem in SEMAINES]


def nettoyer(site: str, e: dict) -> dict | None:
    if not isinstance(e, dict) or not e.get("title") or not e.get("date"):
        return None
    out = {"site": site}
    for k in GARDES:
        v = e.get(k)
        if v not in (None, ""):
            out[k] = str(v)[:200]
    return out


def cle(e: dict) -> tuple:
    return (e["site"], e["date"], e.get("country", ""), e["title"])


def fusionner(anciens: list[dict], nouveaux: list[dict], vu: str) -> tuple[list[dict], int, int]:
    """Ajoute les nouveaux événements ; complète « actual » et « previous » quand ils apparaissent ou changent."""
    index = {cle(e): e for e in anciens}
    ajoutes = completes = 0
    for e in nouveaux:
        k = cle(e)
        if k not in index:
            index[k] = {**e, "vu": vu}
            ajoutes += 1
            continue
        a = index[k]
        for champ in ("actual", "previous", "impact"):
            if e.get(champ) and e.get(champ) != a.get(champ):
                a[champ] = e[champ]
                completes += 1
    return sorted(index.values(), key=lambda e: (e["date"], e["site"], e.get("country", ""), e["title"])), ajoutes, completes


def lire_registre(f: Path = SORTIE) -> list[dict]:
    if not f.exists():
        return []
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def principal() -> int:
    vu = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    etat, recus = {}, []
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=30, follow_redirects=True) as client:
        for site, sem, url in adresses():
            nom = f"{site}:{sem}"
            try:
                if not politesse.autorise(client, url):
                    etat[nom] = "refusé par robots.txt"
                    continue
                r = client.get(url)
                politesse.pause_api(r)
            except Exception as ex:   # réseau : consigné, on continue
                etat[nom] = f"erreur réseau : {str(ex)[:80]}"
                continue
            if r.status_code != 200:
                etat[nom] = f"HTTP {r.status_code}"
                continue
            try:
                d = r.json()
            except ValueError:
                etat[nom] = "réponse non JSON"
                continue
            lignes = [x for x in (nettoyer(site, e) for e in (d if isinstance(d, list) else [])) if x]
            etat[nom] = f"{len(lignes)} événements"
            recus += lignes
    tout, ajoutes, completes = fusionner(lire_registre(), recus, vu)
    if recus:
        SORTIE.parent.mkdir(parents=True, exist_ok=True)
        SORTIE.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in tout), encoding="utf-8")
    print(json.dumps({"adresses": etat, "ajoutes": ajoutes, "completes": completes, "total": len(tout)}, ensure_ascii=False))
    return 0 if recus else 1


if __name__ == "__main__":
    sys.exit(principal())
