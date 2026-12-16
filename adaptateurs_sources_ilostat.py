"""Adaptateur du chômage de l'OIT (collecte_ilostat.py, 2026-12-16).

« ilostat:<fréquence>:<âge>:<pays> » : fréquence A (annuelle, estimations modélisées de l'OIT), Q (trimestrielle) ou
M (mensuelle, chiffres nationaux) ; âge « total » (15 ans et plus) ou « jeunes » (15-24 ans) ; pays en code ISO3.
Rend [(AAAA-MM-01, taux en %)], sans réseau. Exemple : « ilostat:M:jeunes:FRA ».
"""
from __future__ import annotations

import csv
from pathlib import Path

import adaptateurs as ad


def ilostat(reg: Path, frequence: str = "A", age: str = "total", pays: str = "FRA") -> list[tuple[str, float]]:
    f = reg / "ilostat.csv"
    if not f.exists():
        return []
    with f.open(encoding="utf-8") as h:
        return sorted((r["periode"], float(r["valeur"])) for r in csv.DictReader(h)
                      if r["frequence"] == frequence and r["age"] == age and r["pays"] == pays)


ad.ADAPTATEURS["ilostat"] = ilostat
