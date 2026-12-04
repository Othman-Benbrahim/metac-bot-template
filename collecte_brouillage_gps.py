"""Collecte quotidienne du brouillage GPS (gpsjam.org) : séries par pays et par zone maritime (2026-12-04).

Décisions de l'auteur : source autorisée le 2026-11-15 (21 h 35, brouillage_gps.py, banc en ombre) ; collecte
récurrente le 2026-12-04 (21 h 01, « exception » : pas d'API ni de conditions d'usage publiées, lecture des fichiers
quotidiens que charge la carte du site). robots.txt respecté (politesse.autorise) ; au plus une requête toutes les
2 secondes ; gpsjam.org cité comme source (John Wiseman ; données ADS-B Exchange et airplanes.live).

Fichier du jour : https://gpsjam.org/data/<AAAA-MM-JJ>-h3_4.csv (une ligne par hexagone H3 de résolution 4 :
avions à bonne précision de navigation, avions à précision dégradée), publié peu après minuit UTC.
Pour chaque jour et chaque zone, on garde des COMPTES (aucune position d'avion) :
  zones_observees (hexagones où des avions sont passés), zones_jaunes (2 à 10 % d'avions dégradés), zones_rouges
  (plus de 10 %) — seuils et formule de gpsjam : part = (mauvais − 1) / (bons + mauvais).
Zones : chaque pays (centre de l'hexagone dans ses frontières, Natural Earth 1:110 M) et cinq zones maritimes ou de
conflit définies par un rectangle (ci-dessous).
Reprise : les jours manquants sont relevés du plus récent au plus ancien, au plus MAX_JOURS par passage, jusqu'au
2022-02-14 (début de gpsjam) ; l'historique se remplit donc en quelques semaines.
Registre : registre/brouillage-gps.csv (jour, zone [code ISO 2 du pays ou zone_<nom>], zones_observees, zones_jaunes, zones_rouges) ;
registre/brouillage-gps-jours.txt (jours relevés, même vides).
    python collecte_brouillage_gps.py
"""
from __future__ import annotations

import csv
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

import brouillage_gps as bg
import politesse

SORTIE = Path("registre") / "brouillage-gps.csv"
JOURS = Path("registre") / "brouillage-gps-jours.txt"
MAX_JOURS = 60
PAUSE = 2.0
# (nom, lat_min, lat_max, lon_min, lon_max) — rectangles volontairement larges ; une zone peut chevaucher des pays
ZONES = (
    ("zone_baltique", 53.0, 66.0, 9.0, 31.0),
    ("zone_mer_noire", 40.5, 47.5, 27.0, 42.0),
    ("zone_mediterranee_orientale", 29.0, 37.5, 30.0, 40.0),
    ("zone_golfe_ormuz", 22.0, 30.5, 47.0, 60.0),
    ("zone_mer_rouge", 12.0, 28.0, 32.0, 44.0),
)


def niveau(bons: int, mauvais: int) -> str:
    total = bons + mauvais
    if total <= 0:
        return "vide"
    part = (mauvais - 1) / total
    return "rouge" if part > 0.10 else "jaune" if part >= 0.02 else "vert"


def agreger(lignes: list[tuple[str, int, int]], zone_de) -> dict[str, list[int]]:
    """{zone : [observées, jaunes, rouges]} ; zone_de(hex) rend la liste des zones (pays, zones maritimes) d'un hexagone."""
    out: dict[str, list[int]] = {}
    for h, b, m in lignes:
        n = niveau(b, m)
        if n == "vide":
            continue
        for z in zone_de(h):
            c = out.setdefault(z, [0, 0, 0])
            c[0] += 1
            c[1] += n == "jaune"
            c[2] += n == "rouge"
    return out


def faire_zone_de(frontieres: list):
    cache: dict[str, list[str]] = {}

    def zone_de(h: str) -> list[str]:
        if h not in cache:
            try:
                la, lo = bg.centre(h)
            except Exception:
                cache[h] = []
                return cache[h]
            zs = [nom for nom, a0, a1, o0, o1 in ZONES if a0 <= la <= a1 and o0 <= lo <= o1]
            p = bg.pays_du_point(la, lo, frontieres)
            cache[h] = ([p] if p else []) + zs
        return cache[h]
    return zone_de


def deja() -> set[str]:
    try:
        return set(JOURS.read_text(encoding="utf-8").split())
    except OSError:
        return set()


def a_relever(faits: set[str], aujourd_hui: date, n: int = MAX_JOURS) -> list[date]:
    """Jours manquants, du plus récent (hier) au plus ancien (début de gpsjam)."""
    out, d = [], aujourd_hui - timedelta(days=1)
    while d >= bg.DEBUT and len(out) < n:
        if d.isoformat() not in faits:
            out.append(d)
        d -= timedelta(days=1)
    return out


def enregistrer(jour: str, comptes: dict[str, list[int]]) -> None:
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    neuf = not SORTIE.exists()
    with SORTIE.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if neuf:
            w.writerow(["jour", "zone", "zones_observees", "zones_jaunes", "zones_rouges"])
        for z in sorted(comptes):
            w.writerow([jour, z, *comptes[z]])
    with JOURS.open("a", encoding="utf-8") as f:
        f.write(jour + "\n")


def principal() -> int:
    aujourd_hui = datetime.now(timezone.utc).date()
    jours = a_relever(deja(), aujourd_hui)
    if not jours:
        print("brouillage GPS : rien à relever")
        return 0
    lus = absents = erreurs = 0
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60, follow_redirects=True) as c:
        if not politesse.autorise(c, bg.URL_JOUR.format(d=jours[0].isoformat())):
            print("::warning::gpsjam.org : robots.txt refuse la lecture des fichiers ; rien collecté (à signaler à l'auteur)")
            return 0
        try:
            g = c.get(bg.FRONTIERES)
            g.raise_for_status()
            frontieres = bg.charger_frontieres(g.json())
        except Exception as e:
            print(f"frontières illisibles ({type(e).__name__}) ; rien collecté")
            return 1
        zone_de = faire_zone_de(frontieres)
        for d in jours:
            k = d.isoformat()
            time.sleep(PAUSE)
            try:
                r = c.get(bg.URL_JOUR.format(d=k))
            except Exception:
                erreurs += 1
                continue
            if r.status_code == 404:
                # Jour non publié : hier peut ne pas l'être encore (publication après minuit UTC) ; un jour plus ancien
                # absent est noté (trou de gpsjam) pour ne pas le redemander sans fin.
                if d < aujourd_hui - timedelta(days=2):
                    enregistrer(k, {})
                absents += 1
                continue
            if r.status_code != 200:
                erreurs += 1
                continue
            try:
                lignes = bg.lire_jour(r.text)
            except ValueError as e:
                print(f"::warning::gpsjam {k} : format inattendu ({e}) ; arrêt")
                return 1
            enregistrer(k, agreger(lignes, zone_de))
            lus += 1
    print(f"brouillage GPS : {lus} jours relevés, {absents} non publiés, {erreurs} erreurs. "
          "Source : gpsjam.org (John Wiseman ; données ADS-B Exchange, airplanes.live).")
    return 1 if erreurs and not lus else 0


if __name__ == "__main__":
    sys.exit(principal())
