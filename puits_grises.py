"""Puits des hypothèses grises (preenregistrements/puits-grises.md, procédure validée par l'auteur le 2026-12-13 à 5 h 21).

Chaque ligne grise des lots d'actualité et boursier reçoit une cause ; pour une ressource manquante (série trop récente,
pas de période commune, aucune série), on cherche un puits UNE fois : deux requêtes Keenable, le relais des modèles
gratuits choisit au plus un résultat par son numéro (jamais une adresse inventée), Python vérifie (numéro, domaine hors
foule, accès non payant, adresse qui répond, robots.txt). Les ressources nouvelles vont dans un fichier téléchargeable
par page (ressources-DATE.txt), archivé au bout d'un mois par le site. Rien n'entre dans la carte sans l'accord de
l'auteur.
    python puits_grises.py [--sans-agents]
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import adaptateurs as ad
import calibrer as cb
import ecosystemes as ec
import micro_hypotheses as mh

DOSSIER = Path("registre/puits-grises")
ACTU = Path("registre/hypotheses-actualite")
BOURSE = Path("registre/micro-boursieres")
MAX_PAR_SEMAINE = 25
MAX_RESULTATS = 12
FOULE = ("polymarket", "manifold", "kalshi", "metaculus", "predictit", "forecastbench")
ACCES = ("libre", "inscription", "cle", "payant")
CAUSES = {"gabarit": "gabarit absent ou en attente de relecture : se règle au lot suivant",
          "recente": "série trop récente (rien avant 2023)",
          "commune": "pas de période commune entre les deux séries",
          "annuelle": "série annuelle face à un pas plus court : pas testable à ce pas de temps",
          "sans_serie": "compartiment sans série",
          "a_retester": "l'historique est arrivé depuis le lot : testée au lot suivant"}


def _lire(f: Path):
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def _dernier_lot(d: Path) -> dict | None:
    L = sorted(d.glob("lot-*.json"))
    return _lire(L[-1]) if L else None


def ancienne(serie: list) -> bool:
    return any(j[:4] <= mh.FIN_DECOUVERTE for j, _ in serie)


def causes_actualite(lot: dict, S: mh.Series) -> list[dict]:
    """Une entrée par ligne grise : cause et compartiment(s) qui manquent."""
    out = []
    for l in lot.get("lignes") or []:
        if l.get("couleur") != "gris":
            continue
        r = str(l.get("raison") or "")
        if "gabarit" in r:
            out.append({"cause": "gabarit", "manque": []})
            continue
        comps = [c for c in (l.get("de"), l.get("vers")) if c]
        sans = [c for c in comps if c not in S.s]
        if sans:
            out.append({"cause": "sans_serie", "manque": sans})
            continue
        rec = [c for c in comps if not ancienne(S.s[c][1])]
        if "commune" in r and not rec:
            rec = [max(comps, key=lambda c: S.s[c][1][0][0])]          # la série qui commence le plus tard
        out.append({"cause": "commune" if "commune" in r else "recente", "manque": rec})
    return out


def causes_bourse(lot: dict, S: mh.Series) -> list[dict]:
    out = []
    par_source = lot.get("gris_sources")
    if par_source is None:                                     # lots d'avant le 2026-12-13 : liste grise tronquée
        par_source = {}
        for g in lot.get("gris") or []:
            par_source.setdefault(g["source"], {"n": 0, "compartiment": g.get("compartiment")})["n"] += 1
    for src, x in par_source.items():
        nid = x.get("compartiment")
        serie = S.s.get(nid, (None, []))[1] if nid else []
        if serie and cb.pas_jours(serie) > 200:
            cause, manque = "annuelle", []
        elif not serie:
            cause, manque = "sans_serie", [nid] if nid else []
        elif ancienne(serie):
            cause, manque = "a_retester", []
        else:
            cause, manque = "recente", [nid]
        out.extend({"cause": cause, "manque": manque, "source": src} for _ in range(int(x.get("n") or 1)))
    return out


def ressources(entrees: list[dict]) -> Counter:
    """Compartiment → nombre d'hypothèses grises qu'il débloquerait."""
    c = Counter()
    for e in entrees:
        for nid in e["manque"]:
            c[nid] += 1
    return c


def consigne(nid: str, nom: str, theme: str, res: list[dict]) -> list[dict]:
    lignes = "\n".join(f"{i}. {r['titre']} — {r['url']}" for i, r in enumerate(res, 1))
    return [{"role": "system", "content": "Tu es un documentaliste prudent. Tu choisis seulement parmi les résultats "
                                          "numérotés ; tu n'inventes ni adresse ni identifiant."},
            {"role": "user", "content":
                f"Compartiment d'une carte des écosystèmes : « {nom} » (thème {theme}, identifiant {nid}).\n"
                "Il faut une série chronologique PUBLIQUE et gratuite qui le mesure, avec un historique qui commence "
                "AVANT 2023, au pas du jour, de la semaine ou du mois. Voici les résultats d'un moteur de recherche :\n"
                f"{lignes}\n\nChoisis AU PLUS un résultat (son numéro) qui donne une telle série, ou aucun. Réponds en "
                'JSON : {"choix": numéro ou null, "serie": "nom de la série", "debut": "AAAA", '
                '"pas": "jour|semaine|mois|an", "acces": "libre|inscription|cle|payant", "pourquoi": "une phrase"}'}]


def verifier_adresse(url: str, client=None) -> str | None:
    """None si l'adresse répond et que robots.txt l'autorise ; sinon la raison. Jamais d'exception."""
    c = None
    try:
        import httpx
        import politesse
        # en-têtes HTTP : ASCII seulement (2026-12-13 : un « é » faisait tomber toute la tâche)
        c = client or httpx.Client(timeout=20, follow_redirects=True,
                                   headers={"User-Agent": "alphabet-situationnel-bot (public data series search)"})
        if not politesse.autorise(c, url):
            return "refus robots.txt"
        r = c.get(url)
        return None if r.status_code < 400 else f"HTTP {r.status_code}"
    except Exception as e:
        return f"injoignable ({type(e).__name__})"
    finally:
        if client is None and c is not None:
            c.close()


def chercher_puits(nid: str, noeud: dict, compteur, jour: str, chercher=None, demander=None, verifier=None) -> dict:
    import decouverte_ia as dia
    import keenable
    chercher = chercher or keenable.chercher
    demander = demander or dia.demander
    verifier = verifier or verifier_adresse
    theme, nom = nid.split(":")[0], noeud.get("nom", nid)
    res, vus = [], set()
    for q in (f"{theme.replace('-', ' ')} {nom} monthly data series historical download",
              f"{theme.replace('-', ' ')} {nom} série statistique mensuelle historique données"):
        r = chercher(q, jour)
        for x in r.get("resultats") or []:
            if x.get("url") and x["url"] not in vus and not any(f in x.get("domaine", "") for f in FOULE):
                vus.add(x["url"])
                res.append(x)
    res = res[:MAX_RESULTATS]
    if not res:
        return {"statut": "introuvable", "raison": "aucun résultat de recherche"}
    d = demander(consigne(nid, nom, theme, res), compteur) or {}
    try:
        i = int(d.get("choix"))
    except (TypeError, ValueError):
        return {"statut": "introuvable", "raison": "aucun résultat retenu par le modèle"}
    if not 1 <= i <= len(res):
        return {"statut": "introuvable", "raison": "numéro hors liste"}
    x = res[i - 1]
    acces = str(d.get("acces") or "").lower()
    acces = acces if acces in ACCES else "inconnu"
    base = {"serie": str(d.get("serie") or "")[:200], "url": x["url"], "domaine": x.get("domaine", ""),
            "debut": str(d.get("debut") or "")[:4], "pas": str(d.get("pas") or "")[:10], "acces": acces,
            "pourquoi": str(d.get("pourquoi") or "")[:300]}
    if acces == "payant":
        return {**base, "statut": "ecarte", "raison": "accès payant"}
    if base["debut"].isdigit() and base["debut"] > mh.FIN_DECOUVERTE:
        return {**base, "statut": "ecarte", "raison": "historique annoncé trop récent"}
    if base["pas"] == "an":
        return {**base, "statut": "ecarte", "raison": "série annuelle"}
    v = verifier(x["url"])
    if v:
        return {**base, "statut": "ecarte", "raison": v}
    return {**base, "statut": "propose"}


def texte_fichier(page: str, jour: str, L: list[dict]) -> str:
    t = [f"Ressources manquantes — hypothèses {page} — semaine du {jour}",
         "Chaque ressource débloquerait des hypothèses grises. Une seule fois par ressource (pas de doublon).",
         "Procédure : preenregistrements/puits-grises.md du bot. Rien n'entre dans la carte sans ton accord.", ""]
    for i, x in enumerate(L, 1):
        faire = ("à brancher : ton accord suffit" if x["acces"] == "libre" else
                 f"demande ta main : {x['acces']}" if x["acces"] in ("inscription", "cle") else "accès à vérifier")
        t += [f"{i}. {x['nom']} ({x['compartiment']}) — débloquerait {x['debloque']} hypothèse(s) grise(s)",
              f"   série proposée : {x['serie']} (depuis {x['debut'] or '?'}, pas : {x['pas'] or '?'})",
              f"   adresse : {x['url']}", f"   accès : {x['acces']} → {faire}",
              f"   pourquoi : {x['pourquoi']}", ""]
    return "\n".join(t) + "\n"


def principal(agents: bool = True, auj: date | None = None, chercher=None, demander=None, verifier=None) -> dict:
    jour = (auj or datetime.now(timezone.utc).date()).isoformat()
    s = ec.assembler(ec.charger(ec.DOSSIER, automatique=False))
    noeuds = {n["id"]: n for n in s["noeuds"]}
    S = mh.Series(noeuds, ad.REG)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    f_mem = DOSSIER / "memoire.json"
    MEM = _lire(f_mem) or {}
    pages = {"actualite": (ACTU, causes_actualite), "bourse": (BOURSE, causes_bourse)}
    bilan, besoin, page_de = {}, Counter(), {}
    for page, (d, f) in pages.items():
        lot = _dernier_lot(d)
        E = f(lot, S) if lot else []
        bilan[page] = {"lot": (lot or {}).get("date"), "grises": len(E), "causes": dict(Counter(e["cause"] for e in E))}
        for nid, n in ressources(E).items():
            if nid in noeuds:
                besoin[nid] += n
                page_de.setdefault(nid, page)
    a_faire = [nid for nid, _ in besoin.most_common() if nid not in MEM][:MAX_PAR_SEMAINE] if agents else []
    cpt = None
    if a_faire:
        import decouverte_ia as dia
        cpt = dia.Compteur()
    lendemain = (date.fromisoformat(jour) + timedelta(days=1)).isoformat()
    nouveaux = defaultdict(list)
    for nid in a_faire:
        r = chercher_puits(nid, noeuds[nid], cpt, lendemain, chercher, demander, verifier)
        MEM[nid] = {"date": jour, "page": page_de[nid], "debloque": besoin[nid], **r}
        if r["statut"] == "propose":
            nouveaux[page_de[nid]].append({"compartiment": nid, "nom": noeuds[nid].get("nom", nid),
                                           "debloque": besoin[nid], **r})
    f_mem.write_text(json.dumps(MEM, ensure_ascii=False, indent=1), encoding="utf-8")
    fichiers = {}
    for page, L in nouveaux.items():
        d = pages[page][0]
        nomf = d / f"ressources-{jour}.txt"
        nomf.write_text(texte_fichier("d'actualité" if page == "actualite" else "boursières", jour, L), encoding="utf-8")
        fichiers[page] = str(nomf)
    R = {"preenregistrement": "preenregistrements/puits-grises.md", "date": jour,
         "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "pages": bilan,
         "ressources_manquantes": len(besoin), "deja_traitees": sum(1 for n in besoin if n in MEM and n not in a_faire),
         "cherchees": len(a_faire), "proposees": {p: len(L) for p, L in nouveaux.items()},
         "statuts": dict(Counter(MEM[n]["statut"] for n in a_faire)), "fichiers": fichiers,
         "appels_modele": getattr(cpt, "appels", 0)}
    (DOSSIER / "dernier.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--sans-agents", action="store_true")
    a = p.parse_args()
    print(json.dumps(principal(agents=not a.sans_agents), ensure_ascii=False, indent=1))
