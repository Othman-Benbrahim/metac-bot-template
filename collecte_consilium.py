"""Calendrier des réunions du Conseil européen et du Conseil de l'UE (consilium.europa.eu, pages publiques ; décision de
l'auteur du 2026-11-26, 16 h 59 : « let's go »). robots.txt respecté (politesse.autorise) ; seules des dates et des
intitulés de réunion sont gardés. Depuis le 2026-12-04 : flux RSS des réunions (les pages HTML refusent l'accès).

Écrit registre/calendrier-consilium.csv (date, reunion, page). Diagnostic imprimé au premier passage (structure de la
page encore inconnue : on lit les dates « 17 December 2026 » et l'intitulé voisin, et on montre ce qui a été trouvé).
    python collecte_consilium.py
"""
from __future__ import annotations

import csv
import re
import sys
from datetime import datetime
from html import unescape
from pathlib import Path

import httpx

import politesse

# 2026-12-04 (demande de l'auteur : « le calendrier du Conseil est important ») : les pages HTML du calendrier
# refusent l'accès (403) depuis la création de la collecte, mais le Conseil publie un flux RSS PAR TYPE DE RÉUNION
# (www.consilium.europa.eu/en/about-site/rss/), sur la même adresse que ses communiqués, qui répondent. La date de la
# réunion est dans l'adresse de chaque élément (/en/meetings/<formation>/AAAA/MM/JJ ou JJ-JJ/). Groupes de travail
# (wp-*) laissés de côté : trop nombreux, peu utiles aux questions.
FLUX = "https://www.consilium.europa.eu/en/rss/meetings.ashx?cat={}"
CATEGORIES = {"euco": "Conseil européen", "euros": "Sommet de la zone euro", "is": "Sommet international",
              "eurog": "Eurogroupe", "gac": "Conseil Affaires générales", "fac": "Conseil Affaires étrangères",
              "ecofin": "Conseil ECOFIN", "agri": "Conseil Agriculture et pêche", "compet": "Conseil Compétitivité",
              "envi": "Conseil Environnement", "epsco": "Conseil EPSCO", "eycs": "Conseil Éducation, jeunesse, culture",
              "jha": "Conseil Justice et affaires intérieures", "tte": "Conseil Transports, télécoms, énergie",
              "coreper": "Coreper"}
DATE_LIEN = re.compile(r"/en/meetings/[a-z0-9-]+/(20\d\d)/(\d\d)/(\d\d)(?:-\d\d)?/?")
PAUSE = 2.0
SORTIE = Path("registre") / "calendrier-consilium.csv"
DATE = re.compile(r"\b(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|November|December) (20\d\d)\b")
LIEN = re.compile(r'href="(/en/meetings/[a-z0-9-]+/20\d\d/\d\d/\d\d/?)"[^>]*>(.*?)</a>', re.S)


def texte(h: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def lire_flux(xml: str, categorie: str) -> list[dict]:
    """Éléments d'un flux de réunions → {date, reunion, page} ; date tirée de l'adresse (premier jour)."""
    import xml.etree.ElementTree as ET
    out = []
    for item in ET.fromstring(xml).iter("item"):
        lien = (item.findtext("link") or "").strip()
        m = DATE_LIEN.search(lien)
        if not m:
            continue
        titre = texte(item.findtext("title") or "")[:150]
        out.append({"date": f"{m.group(1)}-{m.group(2)}-{m.group(3)}",
                    "reunion": titre or CATEGORIES.get(categorie, categorie), "page": lien})
    return out


def principal() -> int:
    import time
    lignes = {}
    if SORTIE.exists():                                       # on garde l'acquis (les flux ne listent qu'une fenêtre)
        for r in csv.DictReader(SORTIE.open(encoding="utf-8")):
            lignes[(r["date"], r["page"])] = r
    avant = len(lignes)
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60, follow_redirects=True) as c:
        for cat in CATEGORIES:
            u = FLUX.format(cat)
            if not politesse.autorise(c, u):
                print(f"refusé par robots.txt : {u}")
                continue
            try:
                r = c.get(u)
            except Exception as e:
                print(f"{cat} : {type(e).__name__}")
                continue
            time.sleep(PAUSE)
            if r.status_code == 403:
                print("::warning::consilium.europa.eu refuse l'accès aux flux (403) ; refus respecté, arrêt.")
                break
            if r.status_code != 200:
                print(f"{cat} : HTTP {r.status_code}")
                continue
            try:
                lus = lire_flux(r.text, cat)
            except Exception as e:
                print(f"{cat} : flux illisible ({type(e).__name__})")
                continue
            for x in lus:
                lignes[(x["date"], x["page"])] = x
            print(f"{cat:10} {len(lus):3} réunions dans le flux")
    if not lignes:
        print("aucune réunion lue")
        return 0
    with SORTIE.open("w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=["date", "reunion", "page"])
        w.writeheader()
        for k in sorted(lignes):
            w.writerow({c: lignes[k][c] for c in ("date", "reunion", "page")})
    aujourd_hui = datetime.utcnow().date().isoformat()
    a_venir = sorted((k for k in lignes if k[0] >= aujourd_hui))
    print(f"{len(lignes)} réunions au registre ({len(lignes) - avant} nouvelles) ; {len(a_venir)} à venir :")
    for k in a_venir[:12]:
        print("  ", lignes[k]["date"], lignes[k]["reunion"][:80])
    return 0


if __name__ == "__main__":
    sys.exit(principal())
