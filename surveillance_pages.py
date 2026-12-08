"""Surveillance des pages qui trancheront les prochains moments de décision (2026-12-07, accord de l'auteur à 16 h 30 :
« On l'installe sur Oracle », d'après le guide GIJN des outils d'enquête 2026).

L'outil libre changedetection.io (Apache-2.0) tourne sur le serveur Oracle, sur 127.0.0.1:5000 seulement (jamais dans
le tunnel) ; serveur/surveillance_service.sh le garde en marche. Ce script :
1. lit les moments des 14 prochains jours (registre/moments.csv) et les pages officielles qui les trancheront
   (colonne « page » du moment et liens de ecosystemes/sources-resolution.csv pour sa famille) ;
2. vérifie robots.txt (politesse.autorise) AVANT d'ajouter une page, car changedetection.io ne le fait pas ;
   chaque page est lue toutes les 3 heures avec notre identifiant honnête (politesse.UA) ;
3. retire les pages dont tous les moments sont passés depuis plus de 3 jours ;
4. relève les changements (historique de changedetection.io : la première copie sert de base, chaque copie suivante
   est un changement) ;
5. envoie une notification NEUTRE sur le téléphone (ntfy, serveur/notifications.publier) quand une page change dans la
   fenêtre de décision (2 jours avant à 3 jours après le moment), au plus une fois par page et par 12 heures ;
6. garde, pour l'index de recherche (genre « flux », thème « Page qui tranche »), le titre du moment, le lien et la date
   du changement — jamais le texte de la page.

État privé : ~/alphabet/recherche/pages-qui-tranchent.json. Sortie publique : des comptes seulement.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

ICI = Path(__file__).resolve().parent
MOMENTS = ICI / "registre" / "moments.csv"
SOURCES = ICI / "ecosystemes" / "sources-resolution.csv"
BASE = Path(os.environ.get("ALPHABET_BASE") or Path.home() / "alphabet")
DONNEES_CD = BASE / "changedetection" / "donnees"
ETAT = BASE / "recherche" / "pages-qui-tranchent.json"
API = os.environ.get("CHANGEDETECTION_API", "http://127.0.0.1:5000/api/v1")
ETIQUETTE = "pages-qui-tranchent"
HORIZON = 14          # jours à l'avance
APRES = 3             # jours gardés après le moment
AVANT_ALERTE = 2      # fenêtre d'alerte : 2 jours avant…
APRES_ALERTE = 3      # …à 3 jours après le moment
MAXI = 40             # pages surveillées au plus
ESPACEMENT_H = 12     # une alerte par page au plus toutes les 12 heures
GARDE_JOURS = 60      # changements gardés pour l'index
# Pages trop générales ou qui changent sans cesse : Wikidata (fiches modifiées à toute heure), FRED (page d'accueil)
EXCLUS = ("wikidata.org", "fred.stlouisfed.org")


def cle_api(donnees: Path = DONNEES_CD) -> str:
    """La clé est créée par changedetection.io dans son propre fichier ; elle ne quitte jamais le serveur."""
    d = json.loads((donnees / "changedetection.json").read_text(encoding="utf-8"))
    return d["settings"]["application"]["api_access_token"]


def liens_familles(f: Path = SOURCES) -> dict[str, list[str]]:
    out = {}
    L = [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    for l in L[1:]:
        p = [x.strip() for x in l.split("|")]
        if len(p) >= 3:
            out[p[0]] = [u.strip() for u in p[2].split(";") if u.strip()]
    return out


def acceptable(url: str) -> bool:
    p = urlparse(url)
    return p.scheme in ("http", "https") and bool(p.netloc) and not any(x in p.netloc for x in EXCLUS)


def voulues(moments: list[dict], familles: dict[str, list[str]], auj: date) -> list[dict]:
    """Pages à surveiller : une entrée par adresse, avec les moments qu'elle tranchera (le plus proche d'abord)."""
    d0, d1 = (auj - timedelta(days=APRES)).isoformat(), (auj + timedelta(days=HORIZON)).isoformat()
    pages: dict[str, dict] = {}
    for m in sorted(moments, key=lambda m: m["date"]):
        if not (d0 <= m["date"] <= d1):
            continue
        page = m.get("page") or ""
        # Lien général de la famille gardé seulement s'il est sur le même site que la page du moment (la page de
        # décision de la Fed pour une réunion du FOMC, pas celle de la Banque du Japon) et pas déjà couvert par une
        # page plus précise (/en/meetings/ face à /en/meetings/fac/2026/12/14/).
        generaux = [u for u in familles.get(m.get("famille", ""), [])
                    if urlparse(u).netloc == urlparse(page).netloc and not page.startswith(u)]
        for u in [page] + generaux:
            if not acceptable(u):
                continue
            p = pages.setdefault(u, {"url": u, "moments": []})
            if (m["date"], m["evenement"]) not in [(x["date"], x["evenement"]) for x in p["moments"]]:
                p["moments"].append({"date": m["date"], "evenement": m["evenement"],
                                     "famille": m.get("famille", ""), "pays": m.get("pays", "")})
    # les plus proches d'abord si la limite est atteinte
    L = sorted(pages.values(), key=lambda p: (max(p["moments"][0]["date"], auj.isoformat()), p["url"]))
    return L[:MAXI]


def titre_page(p: dict) -> str:
    m = p["moments"][0]
    plus = f" (+{len(p['moments']) - 1})" if len(p["moments"]) > 1 else ""
    return f"{m['date']} · {m['evenement']}{plus}"[:200]


class Api:
    """Petit client de l'interface de changedetection.io (en-tête x-api-key)."""

    def __init__(self, client, cle: str, base: str = API):
        self.c, self.b, self.h = client, base.rstrip("/"), {"x-api-key": cle}

    def liste(self) -> dict:
        r = self.c.get(f"{self.b}/watch", headers=self.h, timeout=30)
        r.raise_for_status()
        return r.json()

    def ajouter(self, url: str, titre: str, ua: str) -> str:
        corps = {"url": url, "title": titre, "tag": ETIQUETTE, "headers": {"User-Agent": ua},
                 "time_between_check": {"hours": 3}, "time_between_check_use_default": False,
                 # trois copies au plus par page (il en faut deux pour voir un changement) : le serveur ne garde pas
                 # d'archive des pages
                 "history_snapshot_max_length": 3}
        r = self.c.post(f"{self.b}/watch", headers=self.h, json=corps, timeout=30)
        r.raise_for_status()
        return r.json()["uuid"]

    def retirer(self, uuid: str) -> None:
        self.c.delete(f"{self.b}/watch/{uuid}", headers=self.h, timeout=30).raise_for_status()

    def historique(self, uuid: str) -> list[int]:
        r = self.c.get(f"{self.b}/watch/{uuid}/history", headers=self.h, timeout=30)
        r.raise_for_status()
        return sorted(int(t) for t in r.json())


def synchroniser(api: Api, pages: list[dict], autorise, ua: str, etat: dict) -> dict:
    """Ajoute les pages voulues (si robots.txt le permet), retire les autres. Les pages d'exemple installées par
    changedetection.io au premier démarrage sont retirées aussi : l'instance ne sert qu'à cet usage."""
    existantes = api.liste()
    par_url = {w.get("url"): u for u, w in existantes.items()}
    voulues_ = {p["url"]: p for p in pages}
    bilan = {"ajoutees": 0, "retirees": 0, "refus_robots": 0, "surveillees": 0}
    for u, w in existantes.items():
        if w.get("url") not in voulues_:
            api.retirer(u)
            etat.get("vus", {}).pop(u, None)
            bilan["retirees"] += 1
    infos = etat.setdefault("pages", {})
    infos.clear()
    for url, p in voulues_.items():
        if url not in par_url:
            if not autorise(url):
                bilan["refus_robots"] += 1
                continue
            par_url[url] = api.ajouter(url, titre_page(p), ua)
            bilan["ajoutees"] += 1
        infos[par_url[url]] = {"url": url, "moments": p["moments"]}
        bilan["surveillees"] += 1
    return bilan


def dans_fenetre(moments: list[dict], quand: datetime) -> dict | None:
    j = quand.date()
    for m in moments:
        d = date.fromisoformat(m["date"])
        if d - timedelta(days=AVANT_ALERTE) <= j <= d + timedelta(days=APRES_ALERTE):
            return m
    return None


def proche(moments: list[dict], quand: datetime) -> dict:
    """Le moment le plus proche du changement (à venir de préférence)."""
    j = quand.date().isoformat()
    venir = [m for m in moments if m["date"] >= j]
    return venir[0] if venir else moments[-1]


def relever(api: Api, etat: dict, maintenant: datetime, decrire=None) -> tuple[list[dict], dict]:
    """Changements depuis le dernier passage. Une page jamais vue sert de base (pas de notification).

    `decrire(moment)` (facultatif) rend la décision lue par règle dans le communiqué officiel, ou None. Une décision
    lue est notifiée une seule fois par moment, même dans les 12 heures d'une alerte précédente (série 2 de la lecture
    par règle, preenregistrements/extraction-regle-serie2.md : 33 justes sur 33)."""
    vus = etat.setdefault("vus", {})
    annoncees = etat.setdefault("decisions_annoncees", {})
    alertes_ = etat.setdefault("alertes", {})
    chg = etat.setdefault("changements", {})
    notifs, bilan = [], {"changements": 0, "notifications": 0}
    for uuid, info in etat.get("pages", {}).items():
        try:
            H = api.historique(uuid)
        except Exception:
            continue
        if not H:
            continue
        if uuid not in vus:
            vus[uuid] = H[-1]
            continue
        nouveaux = [t for t in H[1:] if t > vus[uuid]]
        vus[uuid] = max(H[-1], vus[uuid])
        for t in nouveaux:
            quand = datetime.fromtimestamp(t, timezone.utc)
            m = dans_fenetre(info["moments"], quand) or proche(info["moments"], quand)
            lien = f"{info['url']}#modifiee-{t}"
            chg[lien] = {"titre": f"Page qui tranche « {m['evenement']} » ({m['date']}) : page mise à jour",
                         "date": quand.date().isoformat(), "source": urlparse(info["url"]).netloc}
            bilan["changements"] += 1
        if nouveaux:
            m = dans_fenetre(info["moments"], datetime.fromtimestamp(nouveaux[-1], timezone.utc))
            dernier = alertes_.get(uuid)
            cle_m = f"{m['date']}|{m['evenement']}" if m else ""
            d = None
            if m and decrire and m.get("famille") == "Banque centrale" and cle_m not in annoncees:
                try:
                    d = decrire(m)
                except Exception:
                    d = None
            if d:
                annoncees[cle_m] = maintenant.date().isoformat()
                alertes_[uuid] = maintenant.timestamp()
                notifs.append({"cle": f"decision:{cle_m}", "titre": d,
                               "message": f"Lu par règle dans le communiqué officiel ({m['date']}).",
                               "lien": info["url"], "priorite": 4})
            elif m and (not dernier or maintenant.timestamp() - dernier >= ESPACEMENT_H * 3600):
                alertes_[uuid] = maintenant.timestamp()
                notifs.append({"cle": f"page:{uuid}", "titre": f"La page qui tranchera « {m['evenement']} » a changé",
                               "message": f"Moment du {m['date']}. Page officielle : {urlparse(info['url']).netloc}",
                               "lien": info["url"], "priorite": 3})
    limite = (maintenant.date() - timedelta(days=GARDE_JOURS)).isoformat()
    for l in [l for l, c in chg.items() if c["date"] < limite]:
        del chg[l]
    bilan["notifications"] = len(notifs)
    return notifs, bilan


def documents(etat_f: Path = ETAT) -> list[dict]:
    """Pour l'index (genre « flux ») : titre du moment, lien et date du changement — jamais le texte de la page."""
    try:
        etat = json.loads(etat_f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [{"lien": l, "titre": c["titre"], "date": c["date"], "source": c["source"], "genre": "flux",
             "themes": "Page qui tranche"} for l, c in etat.get("changements", {}).items()]


def lire_moments(f: Path = MOMENTS) -> list[dict]:
    with f.open(encoding="utf-8") as h:
        return list(csv.DictReader(h))


def principal() -> int:
    import httpx
    import politesse
    sys.path.insert(0, str(ICI / "serveur"))
    import notifications

    maintenant = datetime.now(timezone.utc)
    try:
        etat = json.loads(ETAT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        etat = {}
    try:
        cle = cle_api()
    except (OSError, ValueError, KeyError):
        print(json.dumps({"erreur": "changedetection.io pas encore prêt (fichier de réglages absent)"}))
        return 0
    pages = voulues(lire_moments(), liens_familles(), maintenant.date())
    with httpx.Client(follow_redirects=True) as web, httpx.Client(trust_env=False) as local:
        api = Api(local, cle)
        try:
            bilan = synchroniser(api, pages, lambda u: politesse.autorise(web, u), politesse.UA, etat)
        except httpx.HTTPError as e:
            print(json.dumps({"erreur": f"changedetection.io injoignable ({type(e).__name__})"}))
            return 0
        from mise_au_point import extraction_regle as er
        notifs, b2 = relever(api, etat, maintenant, lambda m: er.decision_annoncee(m, web))
    bilan.update(b2)
    sujet = os.environ.get("NTFY_SUJET", "").strip()
    envoyees = 0
    if sujet:
        for n in notifs[:5]:
            try:
                notifications.publier(sujet, n)
                envoyees += 1
            except Exception:
                pass
        if len(notifs) > 5:
            try:
                notifications.publier(sujet, {"cle": "page:plusieurs", "titre": f"{len(notifs) - 5} autres pages qui "
                                              "tranchent ont changé", "priorite": 2})
            except Exception:
                pass
    bilan["notifications_envoyees"] = envoyees
    ETAT.parent.mkdir(parents=True, exist_ok=True)
    ETAT.write_text(json.dumps(etat, ensure_ascii=False, indent=1), encoding="utf-8")
    bilan["changements_gardes"] = len(etat.get("changements", {}))
    print(json.dumps(bilan, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
