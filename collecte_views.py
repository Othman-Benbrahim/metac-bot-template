"""Prévisions VIEWS (Uppsala / PRIO) : morts de la violence d'État par pays et par mois, archivées publication par
publication. ÉTALON SEULEMENT : jamais une entrée du bot ni d'une brique (règle de l'auteur : pas de prévision d'un tiers
en entrée ; 2026-12-12, accord de l'auteur : « les prévisions Views, même si pas utilisées, pourraient servir d'étalon de
comparaison »).

Liste des publications et dates de sortie : wiki du dépôt prio-data/views_api (« Available-datasets »), lu par
`git clone --depth 1` dans /tmp. Une prévision ne vaut comme étalon que pour les mois postérieurs à sa date de sortie.
Données : https://api.viewsforecasting.org/<publication>/cm/sb (JSON paginé), modèles « fatalities » seulement.

Licence : CC BY-SA 4.0 pour les publications à partir de décembre 2026 ; non précisée pour les plus anciennes. Les données
restent donc sur le serveur (~/donnees/views), hors du dépôt public ; seuls des scores de comparaison seront publiés.
    uv run python collecte_views.py [--max 6]
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

import politesse

WIKI = "https://github.com/prio-data/views_api.wiki.git"
API = "https://api.viewsforecasting.org"
DOSSIER = Path.home() / "donnees" / "views"


def publications(md: str) -> list[dict]:
    """Lignes du tableau « Conflict prediction datasets » : publication, mois des dernières données, date de sortie."""
    out = []
    for lig in md.splitlines():
        m = re.match(r"\|\s*(fatalities\d{3}_\d{4}_\d{2}_t\d{2})\s*\|.*?\|\s*(\d{4}-\d{2})\s*\|.*?\|\s*(\d{4}-\d{2}-\d{2})\s*\|", lig)
        if m:
            out.append({"publication": m.group(1), "donnees_jusqu_a": m.group(2), "sortie": m.group(3)})
    return out


def mois_de(month_id: int) -> str:
    """VIEWS : month_id 1 = janvier 1980."""
    a, m = divmod(int(month_id) - 1, 12)
    return f"{1980 + a}-{m + 1:02d}"


def lignes(rows: list[dict]) -> list[tuple[str, str, str, float]]:
    """(pays ISO3, mois, colonne, valeur) pour les colonnes « main » (moyenne prévue, probabilité, etc.)."""
    out = []
    for r in rows:
        iso = r.get("isoab") or r.get("iso") or r.get("country_iso")
        mid = r.get("month_id")
        if not iso or mid is None:
            continue
        for k, v in r.items():
            if "main" in k and isinstance(v, (int, float)):
                out.append((str(iso), mois_de(mid), k, float(v)))
    return out


def telecharger(c: httpx.Client, pub: str) -> list[tuple[str, str, str, float]]:
    url, out = f"{API}/{pub}/cm/sb?pagesize=1000", []
    if not politesse.autorise(c, url):
        raise PermissionError(f"robots.txt : {url}")
    while url:
        r = c.get(url)
        r.raise_for_status()
        d = r.json()
        out += lignes(d.get("data") or [])
        url = d.get("next_page") or None
        time.sleep(1)
    return out


def principal(maxi: int) -> int:
    tmp = Path(tempfile.mkdtemp(prefix="views-wiki-"))
    try:
        subprocess.run(["git", "clone", "-q", "--depth", "1", WIKI, str(tmp / "w")], check=True, timeout=300)
        P = publications((tmp / "w" / "Available-datasets.md").read_text(encoding="utf-8"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    (DOSSIER / "publications.json").write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
    faites, echecs = 0, 0
    with httpx.Client(headers={"User-Agent": politesse.UA, "Accept": "application/json"}, follow_redirects=True,
                      timeout=180) as c:
        for p in P:
            f = DOSSIER / f"{p['publication']}.csv.gz"
            if f.exists() or faites >= maxi:
                continue
            try:
                L = telecharger(c, p["publication"])
            except Exception as e:
                echecs += 1
                print(f"{p['publication']} : échec {type(e).__name__} {str(e)[:160]}")
                continue
            with gzip.open(f, "wt", encoding="utf-8", newline="") as h:
                w = csv.writer(h)
                w.writerow(["pays", "mois", "colonne", "valeur"])
                w.writerows(L)
            faites += 1
            print(f"{p['publication']} (sortie {p['sortie']}) : {len(L)} valeurs")
    print(f"VIEWS : {len(P)} publications listées, {faites} téléchargées, {echecs} échecs, "
          f"{len(list(DOSSIER.glob('*.csv.gz')))} en archive")
    return 0 if not echecs else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=80)
    sys.exit(principal(ap.parse_args().max))
