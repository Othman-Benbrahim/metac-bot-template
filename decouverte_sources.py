"""Découverte de sources à partir des questions Metaculus du bot (2026-12-06, plan validé par l'auteur à 8 h 28).

2026-12-06, 9 h 53 (accord de l'auteur) : la recherche et le jugement passent par une IA (decouverte_ia.py) ; la
méthode ci-dessous, sans modèle et sans coût, ne sert plus qu'en SECOURS quand aucun modèle ne répond. Rotation :
10 questions par jour, les jamais examinées puis les moins récemment examinées.

Méthode mécanique (secours) :
1. pour les questions ouvertes du bot (en priorité celles sans aucun résultat dans nos sources), on prend les noms les
   plus forts (force de ciblage) et les acteurs / sources qui trancheront (registre questions-acteurs.jsonl) ;
2. CANDIDATS : le site officiel de chaque acteur (Wikidata, propriété P856) et les sites d'actualité qui parlent le
   plus du nom fort ces 30 derniers jours (GDELT, requêtes espacées) ;
3. TRI : robots.txt respecté (politesse.autorise) ; un flux RSS ou Atom lisible (annoncé par la page d'accueil ou à une
   adresse courante) avec des articles récents ; pas déjà dans le catalogue ni déjà proposé ou refusé ; jamais un site
   de cotes ou de paris ; au moins un titre récent du flux qui parle du sujet (sauf site officiel d'un acteur) ;
4. au plus MAX_PAR_JOUR propositions, écrites dans ~/alphabet/recherche/sources-proposees.json (privé), avec quelques
   titres récents pour juger sur pièce et la question qui les a fait trouver. L'auteur ajoute ou refuse sur sa page.
On ne garde que des titres et des liens, jamais le texte des articles.
    uv run python decouverte_sources.py
"""
from __future__ import annotations

import json
import re
import sys
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import recherche_index as ri

DOSSIER = ri.INDEX.parent
PROPOSEES = DOSSIER / "sources-proposees.json"
AJOUTEES = DOSSIER / "sources-ajoutees.json"
MAX_PAR_JOUR, MAX_QUESTIONS, PAUSE_GDELT = 10, 10, 6.0
ROTATION = DOSSIER / "decouverte-rotation.json"     # question normée → dernier jour examinée (privé)
UA = {"User-Agent": "alphabet-situationnel-bot/1.0 (recherche ; GitHub Othman-Benbrahim)"}
INTERDITS = re.compile(r"polymarket|kalshi|manifold|metaculus|predictit|betfair|oddschecker|bet365|draftkings|"
                       r"fanduel|smarkets|sportingbet|bwin|unibet|casino|gambl", re.I)
CHEMINS_FLUX = ("/feed", "/rss", "/rss.xml", "/feed.xml", "/atom.xml", "/index.xml", "/news/rss", "/feeds/rss")


def domaine(url: str) -> str:
    d = urlparse(url if "://" in url else "https://" + url).netloc.lower()
    return d[4:] if d.startswith("www.") else d


def connus(catalogue: Path = Path("veille/catalogue.yaml")) -> set[str]:
    """Domaines déjà suivis (catalogue des flux de la carte) et déjà proposés ou ajoutés."""
    out = set()
    try:
        for u in re.findall(r"https?://[^\s\"']+", catalogue.read_text(encoding="utf-8")):
            out.add(domaine(u))
    except OSError:
        pass
    for f in (PROPOSEES, AJOUTEES):
        try:
            for x in json.loads(f.read_text(encoding="utf-8")):
                out.add(x.get("domaine", ""))
        except (OSError, ValueError):
            pass
    return out


def site_officiel(client, nom: str) -> str | None:
    """Site officiel d'un acteur selon Wikidata (P856), ou None."""
    try:
        r = client.get("https://www.wikidata.org/w/api.php", params={"action": "wbsearchentities", "search": nom,
                       "language": "en", "format": "json", "limit": 1}, headers=UA, timeout=20)
        ids = [x["id"] for x in r.json().get("search", [])]
        if not ids:
            return None
        r = client.get("https://www.wikidata.org/w/api.php", params={"action": "wbgetclaims", "entity": ids[0],
                       "property": "P856", "format": "json"}, headers=UA, timeout=20)
        claims = r.json().get("claims", {}).get("P856", [])
        return claims[0]["mainsnak"]["datavalue"]["value"] if claims else None
    except Exception:
        return None


def domaines_gdelt(client, nom: str, n: int = 6) -> list[str]:
    """Sites d'actualité qui parlent le plus de ce nom ces 30 derniers jours (GDELT, liste d'articles)."""
    try:
        time.sleep(PAUSE_GDELT)
        r = client.get("https://api.gdeltproject.org/api/v2/doc/doc", params={"query": f'"{nom}"', "mode": "artlist",
                       "format": "json", "maxrecords": 75, "timespan": "30d"}, headers=UA, timeout=40)
        arts = r.json().get("articles") or []
    except Exception:
        return []
    return [d for d, _ in Counter(domaine(a.get("url", "")) for a in arts if a.get("url")).most_common(n)]


def trouver_flux(client, site: str) -> tuple[str, list[dict]] | None:
    """Adresse d'un flux lisible du site et ses articles (titres, liens, jours), ou None. robots.txt respecté."""
    import collecte_rss
    import politesse
    base = site if "://" in site else "https://" + site
    racine = "{0.scheme}://{0.netloc}".format(urlparse(base))
    candidats = [base] if urlparse(base).path.strip("/") else []   # 2026-12-06 : adresse collée par l'auteur (flux ?)
    try:
        if politesse.autorise(client, base):
            r = client.get(base, headers=UA, timeout=20, follow_redirects=True)
            for m in re.finditer(r"<link[^>]+>", r.text[:200_000], re.I):
                t = m.group(0)
                if re.search(r"application/(rss|atom)\+xml", t, re.I):
                    h = re.search(r'href=["\']([^"\']+)', t, re.I)
                    if h:
                        candidats.append(urljoin(str(r.url), h.group(1)))
    except Exception:
        pass
    candidats += [racine + c for c in CHEMINS_FLUX]
    for url in dict.fromkeys(candidats):
        try:
            if not politesse.autorise(client, url):
                continue
            r = client.get(url, headers=UA, timeout=20, follow_redirects=True)
            if r.status_code != 200 or b"<" not in r.content[:200]:
                continue
            arts = collecte_rss.articles(r.content, titres_seuls=True)
            if arts:
                return str(r.url), arts
        except Exception:
            continue
    return None


VALIDEES = Path("veille/propositions-validees.json")   # 2026-12-07 : proposées par Claude, validées par l'auteur
PROPOSITIONS = DOSSIER / "propositions-auteur.json"   # 2026-12-06, 13 h 12 : sources trouvées à la main par l'auteur


def traiter_propositions(client, auj: date, catalogue: Path = Path("veille/catalogue.yaml")) -> dict:
    """Sources proposées à la main par l'auteur sur la page (section « Briques ») : il les a déjà jugées pertinentes,
    on vérifie seulement qu'elles sont exploitables. Tout passe → ajoutée directement (index au passage suivant) ;
    sinon la raison est affichée sur la page. Contrôles : pas de site de paris ou de prévisions, robots.txt, flux
    lisible, titres de moins de 60 jours."""
    import politesse
    props = _lire(PROPOSITIONS, [])
    # 2026-12-07 : sources proposées par Claude et validées par l'auteur (fichier public veille/propositions-validees.json),
    # reprises une fois dans la même file, mêmes contrôles.
    connues = {x.get("id") for x in props} | {x.get("url") for x in props}
    for x in _lire(VALIDEES, []):
        if x.get("id") not in connues and x.get("url") not in connues:
            props.append({**x, "categorie": x.get("categorie", ""), "statut": "en_attente",
                          "propose_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    attente = [x for x in props if x.get("statut") == "en_attente"]
    if not attente:
        return {"propositions_traitees": 0}
    ajoutees = _lire(AJOUTEES, [])
    suivis = set()
    try:
        suivis = {domaine(u) for u in re.findall(r"https?://[^\s\"']+", catalogue.read_text(encoding="utf-8"))}
    except OSError:
        pass
    compte = Counter()
    for x in attente:
        d = domaine(x.get("url") or "")
        x["traite_le"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        base = x["url"] if "://" in x["url"] else "https://" + x["url"]
        if not d or "." not in d:
            x["statut"], x["raison"] = "refusee", "adresse illisible"
        elif INTERDITS.search(d):
            x["statut"], x["raison"] = "refusee", "site de paris ou de prévisions (règle : jamais en entrée)"
        elif any(a.get("domaine") == d for a in ajoutees):
            x["statut"], x["raison"] = "ajoutee", "déjà ajoutée"
        elif d in suivis:
            x["statut"], x["raison"] = "ajoutee", "déjà suivie par la carte"
        else:
            try:
                ouvert = politesse.autorise(client, base)
            except Exception:
                ouvert = True
            f = trouver_flux(client, base) if ouvert else None
            recents = [a for a in (f[1] if f else []) if (a.get("jour") or "") >= (auj - timedelta(days=60)).isoformat()]
            if not ouvert:
                x["statut"], x["raison"] = "refusee", "robots.txt ferme ce site aux robots"
            elif not f:
                x["statut"], x["raison"] = "sans_flux", "aucun flux RSS : la page est lue directement toutes les 3 heures (ou créer une adresse de lettre)"
            elif not recents:
                x["statut"], x["raison"] = "refusee", "flux trouvé, mais aucun titre depuis 60 jours"
            else:
                x["statut"], x["raison"], x["flux"] = "ajoutee", f"flux trouvé, {len(recents)} titres récents", f[0]
                ajoutees.append({"domaine": d, "flux": f[0], "question": "", "categorie": x.get("categorie", ""),
                                 "mots": x.get("mots") or [],
                                 "origine": "auteur", "ajoutee_le": x["traite_le"]})
        compte[x["statut"]] += 1
    AJOUTEES.write_text(json.dumps(ajoutees, ensure_ascii=False, indent=1), encoding="utf-8")
    PROPOSITIONS.write_text(json.dumps(props, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"propositions_traitees": len(attente), "propositions": dict(compte)}


def evaluer(arts: list[dict], profils: list[tuple[str, dict]], aujourdhui: date) -> dict:
    """Pertinence d'une source par les ASSOCIATIONS de termes (2026-12-06, 9 h 02, l'auteur : les termes génériques
    servent au cadrage, pas à affiner) : un titre récent « couvre » une question ouverte s'il porte plus de la moitié
    de sa force de ciblage (même règle que le mode question). On compte les titres qui couvrent au moins une question
    et les questions différentes couvertes."""
    import recherche_question as rq
    recents = [a for a in arts if a.get("jour", "") >= (aujourdhui - timedelta(days=30)).isoformat()]
    couvrants, questions = [], set()
    for a in recents:
        texte = ri._plat(a.get("titre", ""))
        qs = [q for q, prof in profils if prof["entites"] and rq.ciblage(prof, texte)[2]]
        if qs:
            couvrants.append(a)
            questions.update(qs)
    return {"recents": len(recents), "parlants": len(couvrants), "questions_couvertes": sorted(questions),
            "exemples": [{"titre": a["titre"][:200], "lien": a.get("lien", ""), "jour": a.get("jour")}
                         for a in (couvrants or recents)[:5]]}


MAX_POSSIBLES = 3        # 2026-12-13, 16 h 40 (n°3 de l'auteur) : angles morts des questions possibles, par jour
PEU_ARTICLES = 3


def angles_morts(liste: dict, vues: dict, maxi: int = MAX_POSSIBLES) -> list[dict]:
    """Possibles de la liste du jour presque absents de nos sources (moins de 3 articles en 17 jours) : traités comme
    des questions pour chercher des sources AVANT que la vraie question arrive ; jamais examinés d'abord."""
    out = []
    for p in liste.get("possibles") or []:
        n = p.get("articles_17j")
        if n is None or n >= PEU_ARTICLES:
            continue
        titre = f"{p['nom']} — {(p.get('tournures') or [''])[0]}".strip(" —")
        out.append({"titre": titre[:300], "fin": p.get("jusquau"), "acteurs": [],
                    "sources": [p["source_resolution"]] if p.get("source_resolution") else [],
                    "mots": p.get("mots") or [], "origine": "question possible (angle mort)"})
    out.sort(key=lambda q: vues.get(ri.norme(q["titre"]), ""))
    return out[:maxi]


def principal(client=None, aujourdhui: date | None = None) -> dict:
    import httpx
    import recherche_question as rq
    auj = aujourdhui or datetime.now(timezone.utc).date()
    client = client or httpx.Client()
    c = ri.ouvrir()
    bilan_auteur = traiter_propositions(client, auj)       # 2026-12-06 : les sources de l'auteur d'abord
    deja = connus()
    try:
        proposees = json.loads(PROPOSEES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        proposees = []
    qs = []
    for l in Path("registre/questions-acteurs.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            qs.append(json.loads(l))
        except ValueError:
            pass
    # 2026-12-06, 9 h 50 (accord de l'auteur) : ROTATION. Jamais examinées d'abord, puis les moins récemment
    # examinées ; à égalité, celles sans aucun résultat dans nos sources, puis l'échéance la plus proche.
    def sans_resultat(q):
        r = rq.chercher_question(c, q.get("titre", ""), 50)
        return not [x for x in r["resultats"] if not x.get("exploration")]
    qs_toutes = list(qs)
    vues = _lire(ROTATION, {})
    qs = sorted(qs, key=lambda q: (vues.get(ri.norme(q.get("titre", "")), ""), not sans_resultat(q),
                                   str(q.get("fin") or "")))[:MAX_QUESTIONS]
    # 2026-12-13 (n°3) : angles morts des questions possibles, en plus des questions du bot, par le modèle local
    fp = sorted(Path("registre/questions-possibles").glob("20*.json"))
    am = angles_morts(_lire(fp[-1], {}) if fp else {}, vues)
    for q in qs + am:
        vues[ri.norme(q.get("titre", ""))] = auj.isoformat()
    import os

    import decouverte_ia as dia
    compteur = dia.Compteur()
    if dia.ordre_modeles():                       # 2026-12-06, 9 h 53 : l'IA cherche et juge ; la méthode mécanique
        candidates = []                           # ci-dessous ne sert plus qu'en secours (aucun modèle disponible)
        for q in qs:
            for x in dia.candidats_question(client, q, deja | {y["domaine"] for y in candidates}, auj, compteur):
                candidates.append(x)
        if am:                                    # 2026-12-13, 20 h 51 : tout local (modèle du serveur, sans service extérieur)
            import modeles_locaux as ml
            cpt_local = dia.Compteur()            # compteur à part : les questions du bot n'épuisent pas son plafond
            try:
                serveur = ml.Serveur("ecrivain").__enter__()
            except Exception as e:
                serveur = None
                print(f"angles morts : modèle local indisponible ({type(e).__name__})")
            if serveur:
                try:
                    for q in am:
                        try:
                            candidates += dia.candidats_question(client, q, deja | {y["domaine"] for y in candidates},
                                                                 auj, cpt_local, env=ml.env_local("ecrivain"))
                        except Exception as e:
                            print(f"angle mort « {q['titre'][:60]} » : {type(e).__name__}")
                finally:
                    serveur.__exit__(None, None, None)
        if compteur.modeles and not any(" : " not in m for m in compteur.modeles):
            candidates = None                     # aucune réponse d'IA : secours mécanique
    else:
        candidates = None
    if candidates is not None:
        return {**_ecrire(proposees, candidates, qs, auj, vues, compteur), **bilan_auteur}
    # profils de TOUTES les questions ouvertes : une source est jugée sur l'ensemble des questions qu'elle couvre
    profils = []
    for q in qs_toutes:
        dec = rq.decouper(q.get("titre", ""))
        profils.append((q.get("titre", "")[:300], rq.profil(c, dec)))
    candidates, vus = [], set()
    for q in qs:
        r = rq.chercher_question(c, q.get("titre", ""), 1)
        prio = [p for p in r["decoupage"].get("priorites", []) if p["categorie"] in ("nom propre", "pays")][:2]
        sources_qui_tranchent = set((q.get("sources") or [])[:2])
        pistes = [(s, "site officiel de la source qui tranchera" if n in sources_qui_tranchent else
                   "site officiel d'un acteur", n)
                  for n in (q.get("acteurs") or [])[:3] + (q.get("sources") or [])[:2] if (s := site_officiel(client, n))]
        for p in prio[:1]:
            pistes += [(d, f"média qui parle de « {p['nom']} »", p["nom"]) for d in domaines_gdelt(client, p["nom"])]
        for site, pourquoi, origine in pistes:
            d = domaine(site)
            if not d or d in deja or d in vus or INTERDITS.search(d):
                continue
            vus.add(d)
            f = trouver_flux(client, site)
            if not f:
                continue
            url, arts = f
            ev = evaluer(arts, profils, auj)
            tranche = pourquoi == "site officiel de la source qui tranchera"
            # seule exception à la règle des associations : le site de la source qui TRANCHERA la question
            if not ev["recents"] or (not tranche and not ev["parlants"]):
                continue
            candidates.append({"id": d, "domaine": d, "flux": url, "pourquoi": pourquoi, "origine": origine,
                               "question": q.get("titre", "")[:300], "recents": ev["recents"],
                               "parlants": ev["parlants"], "questions_couvertes": len(ev["questions_couvertes"]),
                               "exemples": ev["exemples"], "date": auj.isoformat(), "statut": "proposee"})
    return {**_ecrire(proposees, candidates, qs, auj, vues, compteur, mode="mécanique (secours)"), **bilan_auteur}


def _lire(f: Path, defaut):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaut


def _ecrire(proposees, candidates, qs, auj, vues, compteur, mode="IA") -> dict:
    # les plus pertinentes d'abord : note de l'IA, puis questions différentes couvertes, puis titres qui couvrent
    candidates.sort(key=lambda x: (x.get("note_ia") or 0, x["questions_couvertes"], x["parlants"] or 0), reverse=True)
    nouvelles = candidates[:MAX_PAR_JOUR]
    PROPOSEES.parent.mkdir(parents=True, exist_ok=True)
    PROPOSEES.write_text(json.dumps(proposees + nouvelles, ensure_ascii=False, indent=1), encoding="utf-8")
    ROTATION.write_text(json.dumps(vues, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"date": auj.isoformat(), "mode": mode, "questions_examinees": len(qs), "nouvelles_propositions": len(nouvelles),
            "en_attente": sum(1 for x in proposees + nouvelles if x.get("statut") == "proposee"),
            "appels_ia": compteur.appels, "jetons_entree": compteur.entree, "jetons_sortie": compteur.sortie,
            "modeles": dict(compteur.modeles), "etapes": dict(sorted(compteur.etapes.items()))}


if __name__ == "__main__":
    print(json.dumps(principal(), ensure_ascii=False))   # chiffres seulement dans le journal
    sys.exit(0)
