"""Adaptateur des alertes aériennes en Ukraine (collecte_alertes_ukraine.py, registre/alertes-ukraine.csv.gz ;
2026-12-12, source repérée dans osint-catalog, accord de l'auteur).

« alertes_ukraine »           : par jour, moyenne sur les oblasts des heures sous alerte (0 à 24) ;
« alertes_ukraine:<oblast> »  : un oblast, nom anglais de la source sans « oblast » (ex. alertes_ukraine:Kharkivska,
                                alertes_ukraine:Kyiv City).
Le dernier jour est omis (souvent incomplet). Lecture seule, aucun réseau.
"""
from __future__ import annotations

import csv
import gzip
from pathlib import Path

import adaptateurs as _ad


def _nom(oblast: str) -> str:
    return oblast.replace(" oblast", "").strip().lower()


def alertes_ukraine(reg: Path, oblast: str | None = None) -> list[tuple[str, float]]:
    f = reg / "alertes-ukraine.csv.gz"
    if not f.exists():
        return []
    par_jour: dict[str, list[float]] = {}
    with gzip.open(f, "rt", encoding="utf-8") as h:
        for r in csv.DictReader(h):
            if oblast and _nom(r["oblast"]) != _nom(oblast):
                continue
            par_jour.setdefault(r["jour"], []).append(float(r["heures"]))
    jours = sorted(par_jour)[:-1]
    return [(j, round(sum(par_jour[j]) / len(par_jour[j]), 4)) for j in jours]


_ad.ADAPTATEURS["alertes_ukraine"] = alertes_ukraine
