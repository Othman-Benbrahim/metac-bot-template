"""Données de l'essai préenregistré marches-bots (preenregistrements/marches-bots.md, validé le 2026-12-11 à 9 h 21).
Sorties, réécrites à chaque passage, sans clé :
  - registre/bots-taux.csv (jour, dgs10) : taux à 10 ans américain (FRED) depuis 1990 ;
  - registre/bots-financement.csv (produit, jour, financement, source) : somme quotidienne des taux de financement des
    contrats perpétuels BTCUSDT et ETHUSDT (API publique de Binance ; sinon Bybit). Aucune cote, aucune prévision.
robots.txt vérifié (les API officielles suivent leurs propres règles, pause entre requêtes).
"""
from __future__ import annotations

import csv
import io
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx

import politesse

REG = Path(os.environ.get("ALPHABET_REGISTRE", "registre"))
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"
BINANCE = "https://fapi.binance.com/fapi/v1/fundingRate"
BYBIT = "https://api.bybit.com/v5/market/funding/history"
PRODUITS = ("BTCUSDT", "ETHUSDT")
DEBUT_MS = int(datetime(2019, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)


def jour_ms(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def cumuler(paires: list[tuple[int, float]]) -> dict[str, float]:
    """(horodatage ms, taux) → jour → somme des taux du jour (doublons d'horodatage comptés une fois)."""
    vus, out = set(), defaultdict(float)
    for t, x in paires:
        if t in vus:
            continue
        vus.add(t)
        out[jour_ms(t)] += x
    return dict(out)


def binance(c: httpx.Client, produit: str) -> list[tuple[int, float]]:
    out, debut = [], DEBUT_MS
    while True:
        r = c.get(BINANCE, params={"symbol": produit, "startTime": debut, "limit": 1000})
        r.raise_for_status()
        L = r.json()
        if not L:
            break
        out += [(int(x["fundingTime"]), float(x["fundingRate"])) for x in L]
        dernier = int(L[-1]["fundingTime"])
        if len(L) < 1000 or dernier <= debut:
            break
        debut = dernier + 1
        time.sleep(1)
    return out


def bybit(c: httpx.Client, produit: str) -> list[tuple[int, float]]:
    out, fin = [], int(time.time() * 1000)
    while fin > DEBUT_MS:
        r = c.get(BYBIT, params={"category": "linear", "symbol": produit, "endTime": fin, "limit": 200})
        r.raise_for_status()
        L = (r.json().get("result") or {}).get("list") or []
        if not L:
            break
        out += [(int(x["fundingRateTimestamp"]), float(x["fundingRate"])) for x in L]
        plus_ancien = min(int(x["fundingRateTimestamp"]) for x in L)
        if plus_ancien >= fin:
            break
        fin = plus_ancien - 1
        time.sleep(1)
    return out


def principal() -> int:
    REG.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=120, follow_redirects=True) as c:
        if politesse.autorise(c, FRED):
            try:
                r = c.get(FRED, params={"id": "DGS10", "cosd": "1990-01-01"})
                r.raise_for_status()
                L = [row for row in csv.reader(io.StringIO(r.text)) if len(row) >= 2 and row[0][:4].isdigit()
                     and row[1] not in (".", "")]
                with open(REG / "bots-taux.csv", "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["jour", "dgs10"])
                    w.writerows(L)
                print(f"DGS10 : {len(L)} jours depuis {L[0][0] if L else '-'}")
            except Exception as e:
                print(f"::warning::DGS10 : {type(e).__name__}")
        lignes = []
        for p in PRODUITS:
            pris = None
            for nom, f_, url in (("binance", binance, BINANCE), ("bybit", bybit, BYBIT)):
                if not politesse.autorise(c, url):
                    continue
                try:
                    paires = f_(c, p)
                    if paires:
                        pris = (nom, cumuler(paires))
                        break
                except Exception as e:
                    print(f"::warning::{nom} {p} : {type(e).__name__} {str(e)[:120]}")
            if pris:
                nom, D = pris
                lignes += [(p, j, f"{x:.8f}", nom) for j, x in sorted(D.items())]
                print(f"{p} : {len(D)} jours ({nom}) depuis {min(D)}")
            else:
                print(f"::warning::{p} : aucune plateforme n'a répondu")
        if lignes:
            with open(REG / "bots-financement.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["produit", "jour", "financement", "source"])
                w.writerows(lignes)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
