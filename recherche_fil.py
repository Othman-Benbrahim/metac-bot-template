"""Fil de notation façon « TikTok » (2026-12-06, idée validée par l'auteur à 9 h 02).

Compose une suite de CARTES à noter, une par écran :
- « source » : une source proposée par la découverte (ajouter / refuser) ;
- « question » : un résultat du mode question pour une question ouverte du bot (« utile pour trancher ? ») ;
- « mot » : un résultat d'un terme du nuage (« pertinent ? »).
Ordre : surtout les plus pertinentes (score), mais environ UNE CARTE SUR QUATRE est choisie là où le système hésite le
plus (score proche de la médiane, ou case d'exploration hors filtres) : sans elles, le classement ne verrait jamais ses
propres erreurs. Les couples déjà notés et les cartes déjà montrées pendant la séance (vus) sont écartés.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import recherche_index as ri
import recherche_question as rq

PART_HESITATION = 0.25
QUESTIONS_PAR_APPEL, PAR_QUESTION, TERMES_PAR_APPEL = 6, 3, 3


def _id(genre: str, q: str, lien: str) -> str:
    import hashlib
    return hashlib.sha1(f"{genre}|{ri.norme(q)}|{lien}".encode()).hexdigest()[:16]


def composer(c, registre: Path, sources: list[dict], notes_donnees, plongeur=None, stats=None, vus=None,
             termes=None, graine=None, carnet=None) -> list[dict]:
    rnd = random.Random(graine)
    vus = set(vus or ())
    sures, hesitantes = [], []
    # sources proposées : les plus pertinentes d'abord
    for x in sorted(sources, key=lambda x: (x.get("questions_couvertes", 0), x.get("parlants", 0)), reverse=True)[:3]:
        i = _id("source", x["id"], x["flux"])
        if i not in vus:
            sures.append({"id": i, "genre": "source", "source": x})
    # résultats du mode question, quelques questions tirées à chaque appel
    qs = []
    if registre.exists():
        for l in registre.read_text(encoding="utf-8").splitlines():
            try:
                qs.append(json.loads(l).get("titre", ""))
            except ValueError:
                pass
    qs = [q for q in dict.fromkeys(qs) if q]
    rnd.shuffle(qs)
    for q in qs[:QUESTIONS_PAR_APPEL]:
        r = rq.chercher_question(c, q, 60, plongeur, stats, carnet=carnet)
        deja = notes_donnees(q)
        res = [x for x in r["resultats"] if x["lien"] not in deja and _id("question", q, x["lien"]) not in vus]
        if not res:
            continue
        vrais = [x for x in res if not x.get("exploration")]
        explo = [x for x in res if x.get("exploration")]
        for x in vrais[:PAR_QUESTION]:
            sures.append({"id": _id("question", q, x["lien"]), "genre": "question", "q": q, "resultat": x,
                          "decoupage": {"priorites": r["decoupage"].get("priorites", [])[:4]}})
        if len(vrais) > PAR_QUESTION:                       # hésitation : le milieu du classement
            m = vrais[len(vrais) // 2]
            hesitantes.append({"id": _id("question", q, m["lien"]), "genre": "question", "q": q, "resultat": m,
                               "decoupage": {"priorites": r["decoupage"].get("priorites", [])[:4]}, "hesitation": True})
        if explo:
            e = explo[0]
            hesitantes.append({"id": _id("question", q, e["lien"]), "genre": "question", "q": q, "resultat": e,
                               "decoupage": {"priorites": r["decoupage"].get("priorites", [])[:4]}, "hesitation": True})
    # résultats des termes du nuage
    for t in (termes or [])[:TERMES_PAR_APPEL]:
        deja = notes_donnees(t)
        import recherche_briques as rbq
        for x in [x for x in rbq.cibler(ri.chercher(c, t, 20), carnet or {}, rbq.cles_texte(t)) if x["lien"] not in deja][:2]:
            i = _id("mot", t, x["lien"])
            if i not in vus:
                sures.append({"id": i, "genre": "mot", "q": t, "resultat": x})
    # mélange : environ une carte sur quatre « hésitante »
    rnd.shuffle(hesitantes)
    out, k = [], 0
    for i, carte in enumerate(sures):
        out.append(carte)
        if (i + 1) % 3 == 0 and k < len(hesitantes):
            out.append(hesitantes[k])
            k += 1
    out += hesitantes[k:k + 2]
    vu = set()
    return [x for x in out if not (x["id"] in vu or vu.add(x["id"]))]
