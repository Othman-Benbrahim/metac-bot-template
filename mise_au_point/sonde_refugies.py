"""Sonde Eurostat réfugiés (décision de l'auteur du 2026-11-30, 14 h 52) : protection temporaire et demandes d'asile.

data.unhcr.org interdit /population/ dans son robots.txt ; remplaçant officiel pour l'Europe : Eurostat, jeux
migr_asytpsm (bénéficiaires de la protection temporaire, mensuel) et migr_asyappctzm (demandes d'asile, mensuel).
Lecture seule, par la vraie fonction du puits ; en cas d'échec, liste des dimensions réelles du jeu.

    python mise_au_point/sonde_refugies.py
"""
from __future__ import annotations

import asyncio
import sys
from datetime import date
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import alphabet_puits as apz

# Passage 1 (run 46434566677) : citizen=UKR vide (Eurostat : codes à 2 lettres) ; asyl_app absent (dimension applicant).
ESSAIS = {
    "protection_temporaire_UE_ukrainiens": ("migr_asytpsm", {"geo": "EU27_2020", "citizen": "UA", "sex": "T", "age": "TOTAL",
                                                             "unit": "PER", "freq": "M"}),
    "protection_temporaire_DE_ukrainiens": ("migr_asytpsm", {"geo": "DE", "citizen": "UA", "sex": "T", "age": "TOTAL",
                                                             "unit": "PER", "freq": "M"}),
    "demandes_asile_UE_syriens": ("migr_asyappctzm", {"geo": "EU27_2020", "citizen": "SY", "sex": "T", "age": "TOTAL",
                                                      "unit": "PER", "applicant": "FRST", "freq": "M"}),
}
BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"


async def principal() -> int:
    for nom, (jeu, filtres) in ESSAIS.items():
        print(f"\n===== {nom} ({jeu}) {filtres}", flush=True)
        try:
            r = await apz.eurostat(jeu, filtres, date(2026, 11, 30))
            pts = r.get("points") or r.get("valeurs") or []
            print(f"OK · {len(pts)} points · premiers {pts[:2]} · derniers {pts[-3:]}")
            if pts:
                continue
            print("VIDE : codes à vérifier")
        except Exception as e:
            print(f"ÉCHEC : {type(e).__name__} {e}"[:400])
        if True:
            try:
                d = httpx.get(BASE + jeu, params={"format": "JSON", "lang": "en", "lastTimePeriod": 1}, timeout=60).json()
                for i, n in zip(d.get("id") or [], d.get("size") or []):
                    cats = list((d["dimension"][i]["category"].get("index") or {}).keys())
                    vus = [c for c in cats if c in ("UA", "UKR", "SY", "SYR", "AF", "AFG")]
                    print(f"  dimension {i} ({n}) : {cats[:15]}{' …' if n > 15 else ''} {('codes vus : ' + str(vus)) if vus else ''}")
            except Exception as e2:
                print(f"  métadonnées : {type(e2).__name__} {e2}"[:300])
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(principal()))
