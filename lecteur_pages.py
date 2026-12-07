"""Lecteur des pages sans RSS (2026-12-07, accord de l'auteur à 15 h 09).

Le premier frein du moteur de recherche est la couverture (banc du 7 décembre : 35 questions sur 60 sans aucun article
utile). Beaucoup de sites pertinents n'ont pas de flux RSS. Pour eux, le serveur lit la page d'actualité comme un flux :
- pages lues : les sources proposées « sans flux » (propositions de l'auteur et propositions validées) et la liste
  publique veille/pages-sans-flux.txt (une page par ligne : adresse | catégorie) ;
- robots.txt vérifié avant chaque page (politesse.autorise), identité claire, une page toutes les 5 secondes ;
- on garde seulement TITRE, LIEN et DATE (règle de l'auteur : jamais le texte des articles) : liens du même site dont le
  texte ressemble à un titre (25 caractères et 4 mots au moins), hors menus et pages de service ;
- date : celle de l'adresse quand elle en contient une (/2026/12/07/), sinon le jour où le lien a été vu la première
  fois ; on garde 60 jours.
État : ~/alphabet/recherche/pages-sans-flux.json ; les titres entrent dans l'index au passage suivant
(recherche_index.principal → documents()).
    uv run python lecteur_pages.py
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import recherche_index as ri

ETAT = ri.INDEX.parent / "pages-sans-flux.json"
LISTE = Path("veille/pages-sans-flux.txt")
PROPOSITIONS = ri.INDEX.parent / "propositions-auteur.json"
TITRE_MIN, MOTS_MIN, GARDE_JOURS, PAUSE = 25, 4, 60, 5
SERVICE = re.compile(r"/(tag|tags|category|categories|author|auteur|search|recherche|login|signin|register|subscribe|"
                     r"abonnement|newsletter|contact|about|a-propos|privacy|cookies?|terms|legal|mentions|feed|rss|"
                     r"wp-login|account|compte|donate|faire-un-don|jobs|careers|events?)(/|$|\?)", re.I)
DATE_URL = re.compile(r"/(20\d\d)[/-](0[1-9]|1[0-2])(?:[/-](0[1-9]|[12]\d|3[01]))?(?:/|-|$)")


class _Liens(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.liens: list[tuple[str, str]] = []
        self._href, self._texte, self._ignore = None, [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("nav", "footer", "header", "script", "style", "aside"):
            self._ignore += 1
        if tag == "a":
            self._href, self._texte = dict(attrs).get("href"), []

    def handle_endtag(self, tag):
        if tag in ("nav", "footer", "header", "script", "style", "aside") and self._ignore:
            self._ignore -= 1
        if tag == "a" and self._href is not None:
            if not self._ignore:
                self.liens.append((self._href, " ".join("".join(self._texte).split())))
            self._href = None

    def handle_data(self, data):
        if self._href is not None:
            self._texte.append(data)


def articles(html: str, page: str) -> list[dict]:
    """Liens d'articles d'une page de liste : même site, texte qui ressemble à un titre, hors pages de service."""
    p = _Liens()
    try:
        p.feed(html)
    except Exception:                                        # noqa: BLE001 — page mal formée : on garde ce qui a été lu
        pass
    site = urlparse(page).netloc.lower().removeprefix("www.")
    vus, out = set(), []
    for href, texte in p.liens:
        if not href or href.startswith(("#", "mailto:", "javascript:", "tel:")):
            continue
        u = urljoin(page, href).split("#", 1)[0]
        pu = urlparse(u)
        if pu.scheme not in ("http", "https") or pu.netloc.lower().removeprefix("www.") != site:
            continue
        if u.rstrip("/") == page.rstrip("/") or pu.path.count("/") < 1 or len(pu.path) < 8 or SERVICE.search(pu.path):
            continue
        if len(texte) < TITRE_MIN or len(texte.split()) < MOTS_MIN or u in vus:
            continue
        vus.add(u)
        m = DATE_URL.search(pu.path)
        out.append({"lien": u, "titre": texte[:300], "date_url": f"{m[1]}-{m[2]}-{m[3] or '01'}" if m else ""})
    return out


def pages_a_lire(liste: Path = LISTE, props: Path = PROPOSITIONS) -> list[dict]:
    out = []
    try:
        for l in liste.read_text(encoding="utf-8").splitlines():
            l = l.strip()
            if l and not l.startswith("#"):
                u, _, cat = l.partition("|")
                out.append({"url": u.strip(), "categorie": cat.strip()})
    except OSError:
        pass
    try:
        for x in json.loads(props.read_text(encoding="utf-8")):
            if x.get("statut") == "sans_flux" and x.get("url"):
                u = x["url"] if "://" in x["url"] else "https://" + x["url"]
                out.append({"url": u, "categorie": x.get("categorie_nom") or x.get("categorie") or ""})
    except (OSError, ValueError):
        pass
    vus, propres = set(), []
    for x in out:
        if x["url"] not in vus:
            vus.add(x["url"])
            propres.append(x)
    return propres


def lire(client, pages: list[dict], etat: dict, auj: date, pause: float = PAUSE) -> dict:
    import politesse
    bilan = {"pages": len(pages), "lues": 0, "refusees": 0, "echecs": 0, "nouveaux": 0}
    for i, pg in enumerate(pages):
        if i:
            time.sleep(pause)
        try:
            if not politesse.autorise(client, pg["url"]):
                bilan["refusees"] += 1
                etat.setdefault("pages", {})[pg["url"]] = {"statut": "refusée par robots.txt", "le": auj.isoformat()}
                continue
            r = client.get(pg["url"], headers={"User-Agent": politesse.UA}, timeout=30)
            if r.status_code >= 400:
                raise ValueError(f"HTTP {r.status_code}")
            A = articles(r.text, pg["url"])
        except Exception as e:                               # noqa: BLE001
            bilan["echecs"] += 1
            etat.setdefault("pages", {})[pg["url"]] = {"statut": f"échec ({type(e).__name__})", "le": auj.isoformat()}
            continue
        bilan["lues"] += 1
        etat.setdefault("pages", {})[pg["url"]] = {"statut": "lue", "le": auj.isoformat(), "articles": len(A)}
        site = urlparse(pg["url"]).netloc.lower().removeprefix("www.")
        for a in A:
            if a["lien"] not in etat.setdefault("articles", {}):
                etat["articles"][a["lien"]] = {"titre": a["titre"], "date": a["date_url"] or auj.isoformat(),
                                               "vu_le": auj.isoformat(), "source": site, "categorie": pg.get("categorie", "")}
                bilan["nouveaux"] += 1
    limite = (auj - timedelta(days=GARDE_JOURS)).isoformat()
    etat["articles"] = {l: a for l, a in etat.get("articles", {}).items() if a["vu_le"] >= limite}
    return bilan


def documents(etat_f: Path = ETAT) -> list[dict]:
    """Pour l'index (genre « flux ») : titres, liens, dates des pages sans RSS."""
    try:
        etat = json.loads(etat_f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [{"lien": l, "titre": a["titre"], "date": a["date"], "source": a["source"], "genre": "flux",
             "themes": a.get("categorie") or "Page sans RSS"} for l, a in etat.get("articles", {}).items()]


def principal() -> int:
    import httpx
    auj = datetime.now(timezone.utc).date()
    try:
        etat = json.loads(ETAT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        etat = {}
    with httpx.Client(follow_redirects=True) as client:
        bilan = lire(client, pages_a_lire(), etat, auj)
    ETAT.parent.mkdir(parents=True, exist_ok=True)
    ETAT.write_text(json.dumps(etat, ensure_ascii=False, indent=1), encoding="utf-8")
    bilan["articles_gardes"] = len(etat.get("articles", {}))
    print(json.dumps(bilan, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
