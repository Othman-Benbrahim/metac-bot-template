"""ACLED agrégé (compte « Open » de l'auteur, 2026-12-13) : séries par pays et semaine, sur le serveur SEULEMENT
(~/donnees/acled/series.csv, écrit par collecte_acled.py) ; ailleurs (GitHub, essais) la série est vide.

acled:<pays>[+<pays>…][:violence|manifestations|morts] — noms de pays d'ACLED, espaces remplacés par « _ »
(ex. acled:Mali+Burkina_Faso+Niger:violence). Somme des pays, par semaine (date du samedi d'ACLED).
"""
from __future__ import annotations

import csv
from pathlib import Path

import adaptateurs as ad

FICHIER = Path.home() / "donnees" / "acled" / "series.csv"


def acled(reg: Path, pays: str, mesure: str = "violence") -> list[tuple[str, float]]:
    if not FICHIER.exists():
        return []
    voulus = {p.replace("_", " ").strip().lower() for p in pays.split("+") if p.strip()}
    out: dict[str, float] = {}
    with FICHIER.open(encoding="utf-8") as h:
        for r in csv.DictReader(h):
            if r["pays"].strip().lower() in voulus:
                out[r["semaine"]] = out.get(r["semaine"], 0.0) + float(r.get(mesure) or 0)
    return sorted(out.items())


ad.ADAPTATEURS["acled"] = acled
