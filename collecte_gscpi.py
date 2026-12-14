"""Indice de pression des chaînes d'approvisionnement (GSCPI, Réserve fédérale de New York), mensuel depuis 1998.

2026-12-14 : proposé par le chercheur de mesures des micro-hypothèses pour « Chaînes d'approvisionnement »
(inflation-mondiale:approvisionnement), retenu par Claude avec l'accord de l'auteur (15 h 20 : « si tu retiens quelque
chose parmi toutes ces propositions, je te laisse le rajouter »). Source publique, robots.txt respecté.
Sortie : registre/gscpi.csv (mois, valeur).
"""
from __future__ import annotations

import csv
import io
import sys
from datetime import date, datetime
from pathlib import Path

import httpx

import politesse

URL = "https://www.newyorkfed.org/medialibrary/research/interactives/gscpi/downloads/gscpi_data.xlsx"
PAGE = "https://www.newyorkfed.org/research/policy/gscpi"


def trouver_lien(html: str) -> str | None:
    """Lien de téléchargement des données sur la page du GSCPI (le chemin du fichier peut changer)."""
    import re
    m = re.search(r'["\'(]([^"\'()]*gscpi[^"\'()]*\.(?:xlsx|csv))', html, re.I)
    if not m:
        return None
    u = m.group(1)
    return u if u.startswith("http") else "https://www.newyorkfed.org" + ("" if u.startswith("/") else "/") + u
SORTIE = Path("registre/gscpi.csv")


def lire_xlsx(octets: bytes) -> list[tuple[str, float]]:
    """Toutes les feuilles : lignes (date, nombre) ; garde la feuille qui en a le plus (les autres sont des notes)."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(octets), read_only=True, data_only=True)
    meilleur: list[tuple[str, float]] = []
    for ws in wb.worksheets:
        vus = []
        for ligne in ws.iter_rows(values_only=True):
            i = next((j for j, c in enumerate(ligne) if isinstance(c, (datetime, date))), None)
            if i is None:
                continue
            d = ligne[i]                                # premier nombre APRÈS la date (une colonne d'index peut la précéder)
            v = next((c for c in ligne[i + 1:] if isinstance(c, (int, float)) and not isinstance(c, bool)), None)
            if v is not None:
                vus.append((f"{d.year:04d}-{d.month:02d}", float(v)))
        if len(vus) > len(meilleur):
            meilleur = vus
    return sorted(dict(meilleur).items())


FORMATS = ("%d-%b-%Y", "%d-%b-%y", "%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%b-%y", "%b-%Y", "%b %Y", "%Y-%m")


def date_texte(x) -> datetime | None:
    if not isinstance(x, str):
        return None
    for f in FORMATS:
        try:
            return datetime.strptime(x.strip(), f)
        except ValueError:
            continue
    return None


def nombre(x) -> float | None:
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    try:
        return float(str(x).strip())
    except ValueError:
        return None


def lire_xls(octets: bytes) -> list[tuple[str, float]]:
    """Ancien format Excel (.xls), que la Fed sert sous le nom gscpi_data.xlsx : même règle que lire_xlsx."""
    import xlrd
    wb = xlrd.open_workbook(file_contents=octets)
    meilleur: list[tuple[str, float]] = []
    for ws in wb.sheets():
        vus = []
        for i in range(ws.nrows):
            types, ligne = ws.row_types(i), ws.row_values(i)
            j, d = None, None
            for k, (t, c) in enumerate(zip(types, ligne)):
                d = xlrd.xldate_as_datetime(c, wb.datemode) if t == xlrd.XL_CELL_DATE else date_texte(c)
                if d is not None:
                    j = k
                    break
            if j is None:
                continue
            v = next((nombre(ligne[k]) for k in range(j + 1, len(ligne)) if nombre(ligne[k]) is not None), None)
            if v is not None:
                vus.append((f"{d.year:04d}-{d.month:02d}", v))
        if len(vus) > len(meilleur):
            meilleur = vus
    if not meilleur:                                   # rien reconnu : montrer le début des feuilles (données publiques)
        for ws in wb.sheets():
            print(f"feuille {ws.name!r} : " + " | ".join(repr(ws.row_values(i)[:4]) for i in range(min(6, ws.nrows))))
    return sorted(dict(meilleur).items())


def principal() -> int:
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60, follow_redirects=True) as c:
        if not politesse.autorise(c, URL):
            print("::warning::GSCPI : refusé par robots.txt ; rien collecté.")
            return 0
        url = URL
        try:
            if politesse.autorise(c, PAGE):
                p = c.get(PAGE)
                url = (trouver_lien(p.text) if p.status_code < 400 else None) or URL
                print(f"page GSCPI : code {p.status_code} ; fichier : {url}")
            r = c.get(url)
            r.raise_for_status()
            if r.content.startswith(b"PK"):
                vals = lire_xlsx(r.content)
            elif r.content.startswith(b"\xd0\xcf\x11\xe0"):   # ancien format .xls (servi sous le nom .xlsx)
                vals = lire_xls(r.content)
            else:                                         # ni l'un ni l'autre : on dit ce qu'on a reçu
                print(f"::warning::GSCPI : reçu {r.headers.get('content-type')} ({len(r.content)} octets), "
                      f"début : {r.content[:120]!r}")
                return 1
        except Exception as e:
            print(f"::warning::GSCPI : {type(e).__name__}: {str(e)[:200]}")
            return 1
    if len(vals) < 24:
        print(f"::warning::GSCPI : {len(vals)} valeurs seulement (format changé ?) ; rien écrit.")
        return 1
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with SORTIE.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mois", "valeur"])
        w.writerows(vals)
    print(f"GSCPI : {len(vals)} mois, de {vals[0][0]} à {vals[-1][0]} (dernier {vals[-1][1]:+.2f}).")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
