"""Adaptateurs de la réserve de sources (registre/reserve/<source>.csv : serie, jour, valeur), 2026-12-13.

Branchés pour débloquer des hypothèses grises (puits des grises, accord de l'auteur le 2026-12-13 à 9 h 36 : « branche
tout ce que tu peux »).
- reserve:<source>:<serie> : la série telle quelle (ex. reserve:conteneurs_sg:teu_SG, trafic mensuel de Singapour) ;
- ioda_coupures[:pays][:seuil] : coupures d'internet vues par IODA (préfixes BGP visibles, depuis janvier 2022).
  Un pays-jour est « en coupure » si ses préfixes visibles tombent sous `seuil` % (90 par défaut) de la médiane des
  7 jours précédents. Sans pays : nombre de pays en coupure ce jour-là ; avec pays : 1 ou 0.
"""
from __future__ import annotations

import csv
import statistics
from pathlib import Path

import adaptateurs as ad


def _lignes(reg: Path, source: str) -> list[dict]:
    f = Path(reg) / "reserve" / f"{source}.csv"
    if not f.exists():
        return []
    return list(csv.DictReader(f.open(encoding="utf-8")))


def reserve(reg: Path, source: str, serie: str) -> list[tuple[str, float]]:
    return sorted((r["jour"], float(r["valeur"])) for r in _lignes(reg, source) if r["serie"] == serie)


def ioda_coupures(reg: Path, pays: str = "", seuil: str = "90") -> list[tuple[str, float]]:
    s = float(seuil) / 100
    par_pays: dict[str, list[tuple[str, float]]] = {}
    for r in _lignes(reg, "ioda"):
        p = r["serie"].split(":")[-1]
        if not pays or p == pays:
            par_pays.setdefault(p, []).append((r["jour"], float(r["valeur"])))
    compte: dict[str, float] = {}
    for p, L in par_pays.items():
        L.sort()
        for i in range(7, len(L)):
            med = statistics.median(v for _, v in L[i - 7:i])
            j, v = L[i]
            compte[j] = compte.get(j, 0.0) + (1.0 if med > 0 and v < s * med else 0.0)
    return sorted(compte.items())


ad.ADAPTATEURS.update({"reserve": reserve, "ioda_coupures": ioda_coupures})
