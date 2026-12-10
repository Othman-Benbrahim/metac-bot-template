"""Cours quotidiens avec plus haut et plus bas (bougies) de Coinbase, pour l'essai sur les questions « atteint avant »
jugées au plus haut ou au plus bas de séance (accord de l'auteur, 2026-12-11, 0 h 42).

API publique de Coinbase Exchange, sans clé : https://api.exchange.coinbase.com/products/{produit}/candles,
granularité 86 400 s (un jour), 300 bougies au plus par requête. robots.txt respecté. On garde seulement : produit,
jour (UTC), ouverture, plus haut, plus bas, clôture. Premier passage : tout l'historique ; ensuite, les jours manquants.

    uv run python collecte_coinbase.py
"""
from __future__ import annotations

import csv
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

import politesse

SORTIE = Path("registre") / "coinbase-ohlc.csv"
BASE = "https://api.exchange.coinbase.com/products/{}/candles"
PRODUITS = {"BTC-USD": "2015-07-20", "ETH-USD": "2016-05-18", "LTC-USD": "2016-08-17", "BCH-USD": "2017-12-20"}
FENETRE = 299            # jours par requête (300 bougies au plus)
CHAMPS = ("produit", "jour", "ouverture", "haut", "bas", "cloture")


def lire(f: Path = SORTIE) -> dict[tuple[str, str], dict]:
    if not f.exists():
        return {}
    return {(r["produit"], r["jour"]): r for r in csv.DictReader(f.open(encoding="utf-8"))}


def bougies(reponse: list) -> list[dict]:
    """Coinbase rend [temps, bas, haut, ouverture, clôture, volume] ; on garde les jours complets."""
    out = []
    for b in reponse if isinstance(reponse, list) else []:
        if not isinstance(b, list) or len(b) < 5:
            continue
        jour = datetime.fromtimestamp(int(b[0]), tz=timezone.utc).date().isoformat()
        out.append({"jour": jour, "ouverture": b[3], "haut": b[2], "bas": b[1], "cloture": b[4]})
    return out


def fenetres(debut: str, fin: str):
    d = date.fromisoformat(debut)
    f = date.fromisoformat(fin)
    while d <= f:
        e = min(f, d + timedelta(days=FENETRE))
        yield d.isoformat(), e.isoformat()
        d = e + timedelta(days=1)


def principal() -> int:
    deja = lire()
    hier = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()   # jour complet seulement
    ajouts, etat = 0, {}
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=30) as client:
        url0 = BASE.format("BTC-USD")
        if not politesse.autorise(client, url0):
            print("refusé par robots.txt")
            return 1
        for produit, origine in PRODUITS.items():
            jours = sorted(j for p, j in deja if p == produit)
            debut = (date.fromisoformat(jours[-1]) + timedelta(days=1)).isoformat() if jours else origine
            n = 0
            for a, b in fenetres(debut, hier):
                try:
                    r = client.get(BASE.format(produit), params={"granularity": 86400, "start": a + "T00:00:00Z",
                                                                  "end": b + "T23:59:59Z"})
                except httpx.HTTPError as ex:
                    etat[produit] = f"erreur réseau : {str(ex)[:60]}"
                    break
                if r.status_code != 200:
                    etat[produit] = f"HTTP {r.status_code}"
                    break
                for x in bougies(r.json()):
                    if x["jour"] <= hier and (produit, x["jour"]) not in deja:
                        deja[(produit, x["jour"])] = {"produit": produit, **x}
                        n += 1
                time.sleep(1.0)     # la documentation demande de ne pas interroger trop souvent
            etat.setdefault(produit, f"{n} jours ajoutés")
            ajouts += n
    if ajouts:
        SORTIE.parent.mkdir(parents=True, exist_ok=True)
        with SORTIE.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CHAMPS)
            w.writeheader()
            for k in sorted(deja):
                w.writerow({c: deja[k][c] for c in CHAMPS})
    print({"produits": etat, "ajoutes": ajouts, "total": len(deja)})
    return 0


if __name__ == "__main__":
    sys.exit(principal())
