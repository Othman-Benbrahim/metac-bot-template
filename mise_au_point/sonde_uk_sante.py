"""Sonde (2026-12-19) : l'outil maladies_animales_angleterre lu depuis le serveur (filtre, nombre de cas). À retirer."""
import asyncio
import sys
from datetime import date

sys.path.insert(0, ".")
import alphabet_puits as ap  # noqa: E402

for m in ("bird-flu", "bluetongue"):
    r = asyncio.run(ap.maladies_animales_angleterre(m, avant=date(2026, 12, 19)))
    pts = r["points"]
    print(m, len(pts), "cas ;", pts[0]["date"] if pts else "-", "→", pts[-1]["date"] if pts else "-")
    for p in pts[-4:]:
        print("   ", p["date"], p["titre"][:140])
    print("   saison 2026-27 (depuis le 1er oct.) :", sum(1 for p in pts if p["date"] >= "2026-10-01"))
