"""Seconde sonde (2026-11-30) : contenu des fichiers de la plateforme fédérale suisse de la sécheresse (BAFU,
data.geo.admin.ch). Lecture seule : structure du JSON hebdomadaire et en-têtes des CSV ; rien n'est enregistré.

    python mise_au_point/sonde_suisse.py
"""
from __future__ import annotations

import io
import json
import sys
import zipfile
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import politesse

INDICE = "https://data.geo.admin.ch/ch.bafu.trockenheitsindex/trockenheitsindex_1/trockenheitsindex_1_2056.json"
ZIPS = {"actuel": "https://data.geo.admin.ch/ch.bafu.trockenheitsdaten-numerisch/trockenheitsdaten-numerisch_current/trockenheitsdaten-numerisch_current.csv.zip",
        "historique": "https://data.geo.admin.ch/ch.bafu.trockenheitsdaten-numerisch/trockenheitsdaten-numerisch_historic/trockenheitsdaten-numerisch_historic.csv.zip"}


def structure(x, prof=0, maxi=3):
    pad = "  " * prof
    if isinstance(x, dict):
        for k, v in list(x.items())[:25]:
            if k == "geometry" or k == "coordinates":
                print(f"{pad}{k}: (géométrie omise)")
                continue
            if isinstance(v, (dict, list)) and prof < maxi:
                print(f"{pad}{k}: {type(v).__name__}" + (f" [{len(v)}]" if isinstance(v, list) else ""))
                structure(v, prof + 1, maxi)
            else:
                print(f"{pad}{k}: {json.dumps(v, ensure_ascii=False)[:160]}")
    elif isinstance(x, list):
        for v in x[:3]:
            structure(v, prof, maxi)


def principal() -> int:
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=180, follow_redirects=True) as c:
        print("===== indice hebdomadaire (semaine en cours)")
        if politesse.autorise(c, INDICE):
            d = c.get(INDICE).json()
            structure(d)
            feats = d.get("features") or []
            cles = {}
            for f in feats:
                for k, v in (f.get("properties") or {}).items():
                    cles.setdefault(k, set()).add(str(v)[:40])
            print(f"\n{len(feats)} entités ; valeurs distinctes par propriété :")
            for k, vs in cles.items():
                print(f"  {k}: {len(vs)} valeurs, ex. {sorted(vs)[:12]}")
        else:
            print("REFUSÉ par robots.txt")
        for nom, url in ZIPS.items():
            print(f"\n===== {nom}")
            if not politesse.autorise(c, url):
                print("REFUSÉ par robots.txt")
                continue
            r = c.get(url)
            print(f"{len(r.content)} octets")
            z = zipfile.ZipFile(io.BytesIO(r.content))
            for i in z.infolist()[:40]:
                print(f"- {i.filename} ({i.file_size} octets)")
            for i in z.infolist()[:6]:
                with z.open(i) as f:
                    tete = io.TextIOWrapper(f, encoding="utf-8", errors="replace")
                    print(f"--- {i.filename}")
                    for _ in range(6):
                        l = tete.readline()
                        if not l:
                            break
                        print("   " + l.rstrip()[:300])
    return 0


if __name__ == "__main__":
    sys.exit(principal())
