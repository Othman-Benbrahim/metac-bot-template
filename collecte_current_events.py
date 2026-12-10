"""Portail « Current events » de Wikipédia (en), une lecture par jour (2026-12-10, accord de l'auteur à 20 h 17 ; sonde
du même jour : robots.txt permet /wiki/Portal:Current_events, interdit /w/api.php ; 16 à 18 événements par jour,
classés par rubrique, chacun avec un ou plusieurs liens de presse).

Chaque jour, on relit les pages des 3 derniers jours (les bénévoles complètent la veille) :
1. chaque événement va DANS LE PUITS, une ligne par lien de presse : titre = la phrase de l'événement (texte de
   Wikipédia, licence CC BY-SA 4.0, famille « wikipedia_ce » pour l'attribution), lien = l'article cité, jour = la page ;
2. les sites cités absents de nos sources, présents dans au moins 3 événements en 14 jours, deviennent des SOURCES
   PROPOSÉES (flux lisible et actif dans la semaine, comme pour Bluesky et Mastodon).
Une page, deux secondes entre deux pages, robots.txt respecté.

    uv run python collecte_current_events.py
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

import collecte_bluesky as cb

WIKI = "https://en.wikipedia.org"
PRIVE = Path(os.environ.get("CURRENT_EVENTS_PRIVE") or Path.home() / "alphabet" / "current-events")
JOURS_RELUS, SEUIL_EVENEMENTS, FENETRE_JOURS = 3, 3, 14
INTERNES = re.compile(r"(^|\.)(wikipedia\.org|wikimedia\.org|wikimediafoundation\.org|wikidata\.org|wiktionary\.org)$")


class _Evenements(HTMLParser):
    """Relève, pour chaque <li>, son texte propre (sans les listes imbriquées) et ses liens externes propres."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pile: list[dict] = []
        self.fini: list[dict] = []
        self.rubrique = ""
        self._titre = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "li":
            self.pile.append({"texte": [], "liens": [], "rubrique": self.rubrique})
        elif tag == "a" and self.pile and "external" in (a.get("class") or "") and (a.get("href") or "").startswith("http"):
            self.pile[-1]["liens"].append(a["href"])
        elif tag == "div" and a.get("role") == "heading":
            self._titre, self.rubrique = True, ""

    def handle_endtag(self, tag):
        if tag == "li" and self.pile:
            self.fini.append(self.pile.pop())
        elif tag == "div" and self._titre:
            self._titre = False

    def handle_data(self, d):
        if self._titre:
            self.rubrique += d
        elif self.pile:
            self.pile[-1]["texte"].append(d)


def evenements(html: str) -> list[dict]:
    p = _Evenements()
    p.feed(html)
    out = []
    for x in p.fini:
        liens = [u for u in dict.fromkeys(x["liens"]) if cb.domaine(u) and not INTERNES.search(cb.domaine(u))]
        texte = " ".join("".join(x["texte"]).split())
        texte = re.sub(r"(\s*\([^()]{1,40}\))+\s*$", "", texte)      # « (Reuters) (AP) » en fin de phrase
        if liens and len(texte) >= 20:
            out.append({"texte": texte[:400], "liens": liens, "rubrique": " ".join(x["rubrique"].split())})
    return out


def page(jour: date) -> str:
    return f"Portal:Current_events/{jour.year}_{jour.strftime('%B')}_{jour.day}"


def ouvrir_base() -> sqlite3.Connection:
    PRIVE.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(PRIVE / "current-events.sqlite")
    c.execute("CREATE TABLE IF NOT EXISTS lien (url TEXT PRIMARY KEY, jour TEXT, domaine TEXT)")
    return c


def noter(c, jour: date, evs: list[dict]) -> list[dict]:
    """Liens jamais vus → lignes du puits."""
    nouveaux = []
    import puits
    for e in evs:
        for u in e["liens"]:
            d = cb.domaine(u)
            if c.execute("SELECT 1 FROM lien WHERE url = ?", (u,)).fetchone():
                continue
            c.execute("INSERT INTO lien VALUES (?, ?, ?)", (u, jour.isoformat(), d))
            if not cb.INTERDITS.search(d) and not puits.satirique(d):
                nouveaux.append({"jour": jour.isoformat(), "lien": u, "titre": e["texte"], "rubrique": e["rubrique"]})
    c.commit()
    return nouveaux


def vers_puits(lignes: list[dict]) -> int:
    import anticipation
    import puits
    return puits.ajouter([{"jour": x["jour"], "lien": x["lien"], "titre": x["titre"], "famille": "wikipedia_ce",
                           "pays": [], "noms": anticipation.noms(x["titre"]), "matieres": []} for x in lignes]) if lignes else 0


def candidats(c, auj: date, deja: set[str]) -> list[tuple[str, int]]:
    import puits
    depuis = (auj - timedelta(days=FENETRE_JOURS)).isoformat()
    out = []
    for d, n in c.execute("SELECT domaine, COUNT(*) FROM lien WHERE jour >= ? GROUP BY domaine HAVING COUNT(*) >= ? "
                          "ORDER BY 2 DESC", (depuis, SEUIL_EVENEMENTS)):
        racine = ".".join(d.split(".")[-2:])
        if (d in deja or racine in deja or cb.ECARTES.search(d) or d in cb.RACCOURCISSEURS or cb.INTERDITS.search(d)
                or puits.satirique(d)):
            continue
        out.append((d, int(n)))
    return out


def principal() -> int:
    import httpx

    import politesse
    auj = datetime.now(timezone.utc).date()
    c = ouvrir_base()
    lus, nouveaux = {}, []
    with httpx.Client(follow_redirects=True, headers={"User-Agent": politesse.UA}, timeout=30) as client:
        for k in range(1, JOURS_RELUS + 1):
            j = auj - timedelta(days=k)
            url = f"{WIKI}/wiki/{page(j)}"
            if not politesse.autorise(client, url):
                lus[j.isoformat()] = "robots"
                continue
            time.sleep(2)
            try:
                r = client.get(url)
            except Exception as e:
                lus[j.isoformat()] = type(e).__name__
                continue
            if r.status_code != 200:
                lus[j.isoformat()] = r.status_code
                continue
            evs = evenements(r.text)
            lus[j.isoformat()] = len(evs)
            nouveaux += noter(c, j, evs)
        n = vers_puits(nouveaux)
        c.execute("DELETE FROM lien WHERE jour < ?", ((auj - timedelta(days=60)).isoformat(),))
        c.commit()
        proposes = cb.proposer(client, auj, lambda deja: candidats(c, auj, deja),
                               lambda k: f"cité dans {k} événements du portail Current events de Wikipédia en "
                                         f"{FENETRE_JOURS} jours", "wikipedia", prive=PRIVE)
    print(json.dumps({"evenements_par_jour": lus, "liens_nouveaux_dans_le_puits": n, "sites_proposes": proposes},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
