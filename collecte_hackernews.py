"""Veille Hacker News (2026-12-10, accord de l'auteur à 16 h 08). API publique officielle, sans clé
(hacker-news.firebaseio.com/v0). Toutes les 3 heures, on lit les 100 premières histoires de la une : titre, lien, score,
nombre de commentaires. Jamais les commentaires.

1. Histoires d'au moins 50 points AVEC un lien externe → DANS LE PUITS (lien, titre, date, site, noms), donc dans le
   moteur, marquées « hackernews ».
2. Sites : un site absent de nos sources qui a eu au moins 3 histoires d'au moins 100 points en 7 jours devient une
   SOURCE PROPOSÉE (flux lisible et actif dans la semaine), comme pour Bluesky et Mastodon.
3. Fichier public du mois (registre/hackernews/sites-AAAA-MM.csv.gz) : par jour et par site, histoires, points cumulés.

    uv run python collecte_hackernews.py
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import os
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import collecte_bluesky as cb

API = "https://hacker-news.firebaseio.com/v0"
REG = Path("registre")
DOSSIER = REG / "hackernews"
RELEVES = REG / "hackernews-releves.csv"
PRIVE = Path(os.environ.get("HACKERNEWS_PRIVE") or Path.home() / "alphabet" / "hackernews")
N_UNE, PAUSE_S = 100, 0.3
SCORE_PUITS, SCORE_SITE, MIN_HISTOIRES, FENETRE_JOURS = 50, 100, 3, 7


def ouvrir_base() -> sqlite3.Connection:
    PRIVE.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(PRIVE / "hackernews.sqlite")
    c.execute("CREATE TABLE IF NOT EXISTS histoire (id INTEGER PRIMARY KEY, jour TEXT, domaine TEXT, url TEXT, "
              "score INTEGER, commentaires INTEGER, au_puits INTEGER DEFAULT 0)")
    return c


def noter(c, items: list[dict]) -> list[dict]:
    """Met à jour les histoires (score maximal vu) ; rend celles qui passent le seuil du puits pour la première fois."""
    nouvelles = []
    for x in items:
        url = (x.get("url") or "").strip()
        if x.get("type") != "story" or not url.startswith("http") or x.get("dead") or x.get("deleted"):
            continue
        dom = cb.domaine(url)
        jour = datetime.fromtimestamp(int(x.get("time") or 0), timezone.utc).date().isoformat()
        score, com = int(x.get("score") or 0), int(x.get("descendants") or 0)
        ancien = c.execute("SELECT score, au_puits FROM histoire WHERE id = ?", (x["id"],)).fetchone()
        au_puits = ancien[1] if ancien else 0
        c.execute("INSERT OR REPLACE INTO histoire VALUES (?, ?, ?, ?, ?, ?, ?)",
                  (x["id"], jour, dom, url, max(score, ancien[0] if ancien else 0), com, au_puits))
        import puits
        if (not au_puits and score >= SCORE_PUITS and (x.get("title") or "").strip() and not cb.INTERDITS.search(dom)
                and not puits.satirique(dom)):
            c.execute("UPDATE histoire SET au_puits = 1 WHERE id = ?", (x["id"],))
            nouvelles.append({"jour": jour, "url": url, "titre": " ".join(x["title"].split())})
    c.commit()
    return nouvelles


def vers_puits(histoires: list[dict]) -> int:
    import anticipation
    import puits
    return puits.ajouter([{"jour": h["jour"], "lien": h["url"], "titre": h["titre"], "famille": "hackernews",
                           "pays": [], "noms": anticipation.noms(h["titre"]), "matieres": []} for h in histoires])


def candidats(c, auj: date, deja: set[str]) -> list[tuple[str, int]]:
    import puits
    depuis = (auj - timedelta(days=FENETRE_JOURS - 1)).isoformat()
    out = []
    for d, n in c.execute("SELECT domaine, COUNT(*) FROM histoire WHERE jour >= ? AND score >= ? GROUP BY domaine "
                          "HAVING COUNT(*) >= ? ORDER BY 2 DESC", (depuis, SCORE_SITE, MIN_HISTOIRES)):
        racine = ".".join(d.split(".")[-2:])
        if (d in deja or racine in deja or cb.ECARTES.search(d) or d in cb.RACCOURCISSEURS or cb.INTERDITS.search(d)
                or puits.satirique(d) or d in {"github.com", "news.ycombinator.com", "arxiv.org"}):
            continue
        out.append((d, int(n)))
    return out


def publier(c, auj: date) -> None:
    mois = auj.isoformat()[:7]
    DOSSIER.mkdir(parents=True, exist_ok=True)
    t = io.StringIO()
    w = csv.writer(t, lineterminator="\n")
    w.writerow(["jour", "domaine", "histoires", "points", "commentaires"])
    w.writerows(c.execute("SELECT jour, domaine, COUNT(*), SUM(score), SUM(commentaires) FROM histoire "
                          "WHERE substr(jour, 1, 7) = ? GROUP BY jour, domaine ORDER BY jour, 4 DESC", (mois,)))
    with gzip.GzipFile(DOSSIER / f"sites-{mois}.csv.gz", "wb", mtime=0) as g:
        g.write(t.getvalue().encode("utf-8"))


def principal() -> int:
    import httpx

    import politesse
    auj = datetime.now(timezone.utc).date()
    c = ouvrir_base()
    with httpx.Client(follow_redirects=True, headers={"User-Agent": politesse.UA}, timeout=20) as client:
        if not politesse.autorise(client, f"{API}/topstories.json"):
            print("robots.txt refuse l'accès")
            return 0
        r = client.get(f"{API}/topstories.json")
        ids = r.json()[:N_UNE] if r.status_code == 200 else []
        items = []
        for i in ids:
            time.sleep(PAUSE_S)
            try:
                x = client.get(f"{API}/item/{i}.json").json()
            except Exception:
                continue
            if isinstance(x, dict):
                items.append(x)
        nouvelles = noter(c, items)
        n_puits = vers_puits(nouvelles) if nouvelles else 0
        c.execute("DELETE FROM histoire WHERE jour < ?", ((auj - timedelta(days=40)).isoformat(),))
        c.commit()
        publier(c, auj)
        proposes = cb.proposer(client, auj, lambda deja: candidats(c, auj, deja),
                               lambda n: f"{n} histoires d'au moins {SCORE_SITE} points à la une de Hacker News en "
                                         f"{FENETRE_JOURS} jours", "hackernews", prive=PRIVE)
    neuf = not RELEVES.exists()
    with RELEVES.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if neuf:
            w.writerow(["releve", "code", "lues", "au_puits", "proposes"])
        w.writerow([datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), r.status_code, len(items), n_puits,
                    len(proposes)])
    print(json.dumps({"code": r.status_code, "histoires_lues": len(items), "au_puits": n_puits,
                      "sites_proposes": proposes}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
