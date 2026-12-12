"""Adaptateurs des sources repérées dans osint-catalog (collecte_osint_catalog.py, 2026-12-12, accord de l'auteur).

« ccc »                    : manifestations par mois aux États-Unis (Crowd Counting Consortium, CC0) ;
« ccc:grands »             : celles dont la taille connue atteint 1 000 personnes ;
« sanctions_uk »           : désignations britanniques par mois, tous régimes (FCDO, OGL v3) ;
« sanctions_uk:<mot> »     : régimes dont le nom contient le mot (ex. sanctions_uk:Russia).
Le dernier mois est omis (souvent incomplet). Point daté du 15. Lecture seule.
"""
from __future__ import annotations

import csv
from pathlib import Path

import adaptateurs as _ad


def ccc(reg: Path, quoi: str = "evenements") -> list[tuple[str, float]]:
    f = reg / "ccc-manifestations.csv"
    if not f.exists():
        return []
    col = "grands" if quoi == "grands" else "evenements"
    with open(f, encoding="utf-8") as h:
        L = [(r["mois"], float(r[col])) for r in csv.DictReader(h)]
    return [(f"{m}-15", v) for m, v in sorted(L)[:-1]]


def sanctions_uk(reg: Path, regime: str | None = None) -> list[tuple[str, float]]:
    f = reg / "sanctions-uk.csv"
    if not f.exists():
        return []
    par: dict[str, float] = {}
    with open(f, encoding="utf-8") as h:
        for r in csv.DictReader(h):
            if regime and regime.lower() not in r["regime"].lower():
                continue
            par[r["mois"]] = par.get(r["mois"], 0.0) + float(r["designations"])
    if not par:
        return []
    mois = sorted(par)
    tous, (a, m) = [], (int(mois[0][:4]), int(mois[0][5:7]))       # mois sans désignation : 0
    while f"{a}-{m:02d}" <= mois[-1]:
        tous.append(f"{a}-{m:02d}")
        a, m = (a + (m == 12), m % 12 + 1)
    return [(f"{x}-15", par.get(x, 0.0)) for x in tous[:-1]]


_ad.ADAPTATEURS["ccc"] = ccc
_ad.ADAPTATEURS["sanctions_uk"] = sanctions_uk
