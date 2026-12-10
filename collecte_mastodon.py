"""Veille Mastodon par les TENDANCES (2026-12-10 ; plan proposé après la sonde du même jour, choix (b) de l'auteur à
15 h 26 : toutes les instances que robots.txt permet à notre robot).

Sonde : fil public fermé sans compte sur les trois plus grandes instances (422), flux en direct fermé partout (401),
comptes de médias presque absents ; mais LIENS ET MOTS-DIÈSES EN TENDANCE ouverts partout. Donc, toutes les 3 heures,
deux appels par instance (2 s entre requêtes, robots.txt respecté) :
1. liens en tendance (/api/v1/trends/links, 2 pages de 20) : titre, lien, date, site, et pour chaque jour des 7
   derniers le nombre de comptes qui l'ont partagé. Les articles vont DANS LE PUITS (lien, titre, date, site, noms ;
   jamais de message), donc dans le moteur de recherche. Les sites alimentent les SOURCES PROPOSÉES (même seuil que
   Bluesky : au moins 20 comptes en 7 jours, site absent de nos sources, flux lisible et actif dans la semaine).
2. mots-dièses en tendance (/api/v1/trends/tags) : usage par jour (comptes, messages), pour les pics d'attention.
Aucun message, aucun nom de particulier n'est lu ni gardé. Relevés par instance (codes HTTP) : une instance fermée ne
passe jamais pour un silence.

Instances : registre/mastodon-instances.txt (une par ligne, modifiable). Comptes de partage : pour un même lien et un
même jour, on garde le MAXIMUM vu sur toutes les instances (une instance voit aussi ce qui vient des autres ; additionner
compterait deux fois les mêmes partages).

    uv run python collecte_mastodon.py
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import collecte_bluesky as cb

REG = Path("registre")
INSTANCES = REG / "mastodon-instances.txt"
RELEVES = REG / "mastodon-releves.csv"
DOSSIER = REG / "mastodon"
PRIVE = Path(os.environ.get("MASTODON_PRIVE") or Path.home() / "alphabet" / "mastodon")
PAUSE_S = 2.0
SEUIL_COMPTES, FENETRE_JOURS = 20, 7


def lire_instances() -> list[str]:
    try:
        return [l.strip().lower() for l in INSTANCES.read_text(encoding="utf-8").splitlines()
                if l.strip() and not l.startswith("#")]
    except OSError:
        return []


def appel(client, base: str, chemin: str, **p):
    import politesse
    time.sleep(PAUSE_S)
    try:
        r = client.get(f"https://{base}{chemin}", params=p, headers={"User-Agent": politesse.UA}, timeout=20)
        ok = r.headers.get("content-type", "").startswith("application/json")
        return r.status_code, (r.json() if ok and r.status_code == 200 else None)
    except Exception as e:
        return type(e).__name__, None


def jour_de(s: str) -> str:
    """history[].day : horodatage Unix (en secondes) du début du jour."""
    try:
        return datetime.fromtimestamp(int(s), timezone.utc).date().isoformat()
    except (TypeError, ValueError):
        return ""


def ouvrir_base() -> sqlite3.Connection:
    PRIVE.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(PRIVE / "tendances.sqlite")
    c.execute("CREATE TABLE IF NOT EXISTS lien (url TEXT, jour TEXT, domaine TEXT, comptes INTEGER, instances TEXT, "
              "PRIMARY KEY (url, jour))")
    c.execute("CREATE TABLE IF NOT EXISTS tag (tag TEXT, jour TEXT, instance TEXT, comptes INTEGER, messages INTEGER, "
              "PRIMARY KEY (tag, jour, instance))")
    c.execute("CREATE TABLE IF NOT EXISTS vu (url TEXT PRIMARY KEY, jour TEXT)")
    return c


def noter_liens(c, base: str, liens: list[dict]) -> list[dict]:
    """Met à jour les comptes de partage (maximum par lien et par jour) ; rend les articles jamais vus (pour le puits)."""
    nouveaux = []
    for x in liens:
        url = (x.get("url") or "").strip()
        dom = cb.domaine(url)
        if not url.startswith("http") or not dom:
            continue
        for h in x.get("history") or []:
            j, k = jour_de(h.get("day")), int(h.get("accounts") or 0)
            if not j or k <= 0:
                continue
            ancien = c.execute("SELECT comptes, instances FROM lien WHERE url = ? AND jour = ?", (url, j)).fetchone()
            insts = set((ancien[1] if ancien else "").split()) | {base}
            c.execute("INSERT OR REPLACE INTO lien VALUES (?, ?, ?, ?, ?)",
                      (url, j, dom, max(k, ancien[0] if ancien else 0), " ".join(sorted(insts))))
        if c.execute("SELECT 1 FROM vu WHERE url = ?", (url,)).fetchone():
            continue
        c.execute("INSERT INTO vu VALUES (?, ?)", (url, date.today().isoformat()))
        import puits
        if (x.get("title") or "").strip() and not cb.INTERDITS.search(dom) and not puits.satirique(dom):
            nouveaux.append(x)
    c.commit()
    return nouveaux


def noter_tags(c, base: str, tags: list[dict]) -> None:
    for t in tags:
        nom = (t.get("name") or "").lower()[:80]
        for h in t.get("history") or []:
            j = jour_de(h.get("day"))
            if nom and j:
                c.execute("INSERT OR REPLACE INTO tag VALUES (?, ?, ?, ?, ?)",
                          (nom, j, base, int(h.get("accounts") or 0), int(h.get("uses") or 0)))
    c.commit()


def vers_puits(articles: list[dict], auj: date) -> int:
    import anticipation
    import puits
    lignes = []
    for x in articles:
        j = str(x.get("published_at") or "")[:10] or auj.isoformat()
        if j > auj.isoformat() or j < (auj - timedelta(days=30)).isoformat():
            j = auj.isoformat()
        titre = " ".join((x.get("title") or "").split())
        lignes.append({"jour": j, "lien": x["url"], "titre": titre, "famille": "mastodon", "pays": [],
                       "noms": anticipation.noms(titre), "matieres": []})
    return puits.ajouter(lignes) if lignes else 0


def candidats(c, auj: date, deja: set[str]) -> list[tuple[str, int]]:
    depuis = (auj - timedelta(days=FENETRE_JOURS - 1)).isoformat()
    out = []
    for d, k in c.execute("SELECT domaine, SUM(comptes) FROM lien WHERE jour >= ? GROUP BY domaine HAVING SUM(comptes) >= ? "
                          "ORDER BY 2 DESC", (depuis, SEUIL_COMPTES)):
        racine = ".".join(d.split(".")[-2:])
        import puits
        if (d in deja or racine in deja or cb.ECARTES.search(d) or d in cb.RACCOURCISSEURS or cb.INTERDITS.search(d)
                or puits.satirique(d)):
            continue
        out.append((d, int(k)))
    return out


def publier(c, auj: date) -> None:
    """Fichiers publics du mois (comptes seulement) : sites par jour, mots-dièses par jour."""
    import gzip
    import io
    mois = auj.isoformat()[:7]
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for nom, champs, req in (
            ("sites", ["jour", "domaine", "comptes", "liens", "instances"],
             "SELECT jour, domaine, SUM(comptes), COUNT(*), MAX(LENGTH(instances) - LENGTH(REPLACE(instances, ' ', '')) + 1) "
             "FROM lien WHERE substr(jour, 1, 7) = ? GROUP BY jour, domaine ORDER BY jour, 3 DESC"),
            ("mots-dieses", ["jour", "tag", "comptes", "messages", "instances"],
             "SELECT jour, tag, MAX(comptes), MAX(messages), COUNT(*) FROM tag WHERE substr(jour, 1, 7) = ? "
             "GROUP BY jour, tag ORDER BY jour, 3 DESC")):
        t = io.StringIO()
        w = csv.writer(t, lineterminator="\n")
        w.writerow(champs)
        w.writerows(c.execute(req, (mois,)))
        with gzip.GzipFile(DOSSIER / f"{nom}-{mois}.csv.gz", "wb", mtime=0) as g:
            g.write(t.getvalue().encode("utf-8"))


def noter_releves(lignes: list[dict]) -> None:
    neuf = not RELEVES.exists()
    with RELEVES.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["releve", "instance", "liens_code", "liens", "tags_code", "tags"])
        if neuf:
            w.writeheader()
        w.writerows(lignes)


def principal() -> int:
    import httpx

    import politesse
    auj = datetime.now(timezone.utc).date()
    c = ouvrir_base()
    releve = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rel, nouveaux = [], []
    with httpx.Client(follow_redirects=True) as client:
        for base in lire_instances():
            if not politesse.autorise(client, f"https://{base}/api/v1/trends/links"):
                rel.append({"releve": releve, "instance": base, "liens_code": "robots", "liens": 0, "tags_code": "robots",
                            "tags": 0})
                continue
            liens, code_l = [], None
            for offset in (0, 20):
                code_l, d = appel(client, base, "/api/v1/trends/links", limit=20, offset=offset)
                if not isinstance(d, list):
                    break
                liens += d
                if len(d) < 20:
                    break
            nouveaux += noter_liens(c, base, liens)
            code_t, tags = appel(client, base, "/api/v1/trends/tags", limit=20)
            tags = tags if isinstance(tags, list) else []
            noter_tags(c, base, tags)
            rel.append({"releve": releve, "instance": base, "liens_code": code_l, "liens": len(liens),
                        "tags_code": code_t, "tags": len(tags)})
        n_puits = vers_puits(nouveaux, auj)
        c.execute("DELETE FROM lien WHERE jour < ?", ((auj - timedelta(days=40)).isoformat(),))
        c.execute("DELETE FROM vu WHERE jour < ?", ((auj - timedelta(days=40)).isoformat(),))
        c.commit()
        publier(c, auj)
        proposes = cb.proposer(client, auj, lambda deja: candidats(c, auj, deja),
                               lambda k: f"en tendance sur Mastodon : {k} partages de comptes en {FENETRE_JOURS} jours",
                               "mastodon", prive=PRIVE)
    noter_releves(rel)
    print(json.dumps({"instances": len(rel), "lisibles": sum(1 for r in rel if r["liens_code"] == 200),
                      "liens_lus": sum(int(r["liens"]) for r in rel), "articles_dans_le_puits": n_puits,
                      "sites_proposes": len(proposes),
                      "fermees": [r["instance"] for r in rel if r["liens_code"] != 200]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
