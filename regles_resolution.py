"""Lecteur des règles de résolution des questions de prix (préenregistrement marches-regles.md, validé le 2026-12-11).

Dans le titre et les critères de résolution, il relève :
- place : la source qui fait foi (coinbase, binance, coingecko, coinmarketcap, kraken, bitstamp, cme, nymex, ice,
  yahoo, bloomberg, fred, eia, polygon, pyth, chainlink) ; « inconnue » sinon ;
- coupure : l'heure de référence (« new_york » : ET, EST, EDT, New York ; « utc » : UTC, GMT) ; « inconnue » sinon ;
- forme : « cloture » (close, closing, settle), « seance » (at any time, reach, hit, touch, trade above, high, low,
  intraday, any 1-minute candle), « moyenne » (average) ; « inconnue » sinon ;
- produit : « contrat » (futures, front-month, contract month), « comptant » (spot) ; « inconnu » sinon.
Règles fixées AVANT de voir les étiquettes de l'auteur.
"""
from __future__ import annotations

import re

PLACES = ("coinbase", "binance", "coingecko", "coinmarketcap", "kraken", "bitstamp", "cme", "nymex", "ice futures",
          "yahoo", "bloomberg", "fred", "eia", "polygon", "pyth", "chainlink")
NY = re.compile(r"\b(ET|EST|EDT|New York)\b")
UTC = re.compile(r"\b(UTC|GMT)\b")
CLOTURE = re.compile(r"\b(close[sd]?|closing|settle[sd]?|settlement)\b", re.I)
SEANCE = re.compile(r"\b(at any (point|time)|reach(es|ed)?|hits?|touch(es|ed)?|trades? (above|below|at)|intraday|"
                    r"(daily |all[- ]time )?highs?|lows?|any (1|one)[- ]minute candle|1-minute candle)\b", re.I)
MOYENNE = re.compile(r"\baverage\b", re.I)
CONTRAT = re.compile(r"\b(futures?|front[- ]month|contract month)\b", re.I)
COMPTANT = re.compile(r"\bspot\b", re.I)


def lire(texte: str) -> dict:
    t = texte or ""
    bas = t.lower()
    place = next((p.split()[0] for p in PLACES if p in bas), "inconnue")
    ny, utc = NY.search(t), UTC.search(t)
    coupure = "new_york" if ny and not utc else "utc" if utc and not ny else ("les_deux" if ny and utc else "inconnue")
    c, s, m = CLOTURE.search(t), SEANCE.search(t), MOYENNE.search(t)
    forme = "moyenne" if m else "cloture" if c and not s else "seance" if s and not c else ("les_deux" if c and s else "inconnue")
    produit = "contrat" if CONTRAT.search(t) else "comptant" if COMPTANT.search(t) else "inconnu"
    return {"place": place, "coupure": coupure, "forme": forme, "produit": produit}
