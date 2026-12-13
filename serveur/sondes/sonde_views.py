"""Sonde : colonnes et mois des publications VIEWS archivées (~/donnees/views), pour écrire le préenregistrement de
l'étalon (2026-12-13). Affiche seulement des noms de colonnes, des comptes et des bornes de mois."""
import csv
import gzip
import json
from collections import Counter
from pathlib import Path

D = Path.home() / "donnees" / "views"
fs = sorted(D.glob("*.csv.gz"))
print("publications :", len(fs), [f.stem for f in fs[:3]], "…", [f.stem for f in fs[-3:]])
for f in (fs[0], fs[len(fs) // 2], fs[-1]) if fs else ():
    cols, mois, pays = Counter(), set(), set()
    with gzip.open(f, "rt", encoding="utf-8") as h:
        for r in csv.DictReader(h):
            cols[r["colonne"]] += 1
            mois.add(r["mois"])
            pays.add(r["pays"])
    print(f.stem, dict(cols), "mois", min(mois), max(mois), len(mois), "pays", len(pays))
for x in sorted(D.glob("*.json")):
    print(x.name, x.read_text(encoding="utf-8")[:600])
