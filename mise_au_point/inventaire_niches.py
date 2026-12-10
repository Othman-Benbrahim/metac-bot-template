"""Inventaire descriptif des niches (accord de l'auteur, 2026-12-10, 22 h 09 et 22 h 11) : combien de questions déjà
résolues, HORS Metaculus, relèvent de chaque piste (tribunaux, Congrès, règles fédérales, statistiques publiées), découpées
en couches emboîtées (principe de la matriochka), avec leur taux de « oui » et leur horizon. Comptage seul : aucun
modèle, aucune probabilité, aucun réglage. Sortie : registre/inventaire-niches.json.

    uv run python mise_au_point/inventaire_niches.py
"""
from __future__ import annotations

import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
FICHIERS = (RACINE / "registre" / "jugement-questions.jsonl", RACINE / "registre" / "mise-au-point" / "questions.jsonl")
SORTIE = RACINE / "registre" / "inventaire-niches.json"

# piste → [(couche, motif)] ; une question va dans la PREMIÈRE couche qui la reconnaît (du plus précis au plus large)
PISTES = {
    "tribunaux": [
        ("cour suprême des États-Unis", r"\b(supreme court|scotus)\b"),
        ("inculpation, procès, condamnation", r"\b(indict\w*|convict\w*|sentenc\w*|guilty|acquit\w*|trial)\b"),
        ("décision d'un juge ou d'une cour (autres)", r"\b(court|judge|ruling|rules? (on|that|in favor)|injunction|appeals?)\b"),
        ("procès civil, accord amiable", r"\b(lawsuit|sue[sd]?|settle\w*)\b"),
    ],
    "congres": [
        ("nomination confirmée par le Sénat", r"\b(confirm\w*)\b.*\bsenate\b|\bsenate\b.*\bconfirm\w*"),
        ("budget, plafond de la dette, paralysie", r"\b(shutdown|debt ceiling|appropriations?|continuing resolution|budget)\b"),
        ("vote d'un texte (chambre, Sénat, loi)", r"\b(bill|act|legislation|pass(es|ed)? the (house|senate)|signed into law|law)\b.*\b(congress|house|senate)\b|\b(congress|house|senate)\b.*\b(bill|act|legislation|law)\b"),
        ("Congrès, autres", r"\b(congress|filibuster|speaker of the house|impeach\w*)\b"),
    ],
    "regles_federales": [
        ("agence fédérale : règle, approbation", r"\b(fda|epa|fcc|ftc|sec|faa|fda approv\w*)\b.*\b(rule|approv\w*|ban|regulat\w*|authoriz\w*)\b"),
        ("décret présidentiel", r"\bexecutive orders?\b"),
        ("droits de douane, tarifs", r"\b(tariffs?|duties)\b"),
        ("réglementation (autres)", r"\b(regulation|regulat\w+|final rule|proposed rule|federal register)\b"),
    ],
    "statistiques_publiees": [
        ("inflation", r"\b(cpi|inflation|pce)\b"),
        ("emploi, chômage", r"\b(unemployment|nonfarm|payrolls?|jobless|jobs report)\b"),
        ("PIB, récession", r"\b(gdp|recession)\b"),
        ("taux directeurs", r"\b(fed funds|interest rates?|rate (cut|hike)|basis points)\b"),
    ],
}


def lire():
    vus = set()
    for f in FICHIERS:
        if not f.exists():
            continue
        for l in f.read_text(encoding="utf-8").splitlines():
            d = json.loads(l)
            if d.get("source") == "metaculus":          # règle : rien de construit ni mesuré sur Metaculus
                continue
            cle = (d.get("source"), str(d.get("id")))
            if cle in vus:
                continue
            vus.add(cle)
            yield d


def classer(titre: str):
    for piste, couches in PISTES.items():
        for nom, motif in couches:
            if re.search(motif, titre, re.I):
                return piste, nom
    return None


def principal() -> dict:
    g = defaultdict(list)
    total = 0
    for d in lire():
        total += 1
        c = classer(d.get("titre", ""))
        if c:
            g[c].append(d)
    out = {"questions_lues_hors_metaculus": total, "pistes": {}}
    for piste, couches in PISTES.items():
        bloc = {}
        for nom, _ in couches:
            q = g.get((piste, nom), [])
            if not q:
                bloc[nom] = {"n": 0}
                continue
            src = defaultdict(int)
            for x in q:
                src[x["source"]] += 1
            hz = [x["horizon"] for x in q if isinstance(x.get("horizon"), (int, float))]
            bloc[nom] = {"n": len(q), "part_oui": round(sum(int(x["issue"]) for x in q) / len(q), 3),
                         "horizon_median_jours": statistics.median(hz) if hz else None,
                         "sources": dict(sorted(src.items(), key=lambda kv: -kv[1])),
                         "annees": f'{min(x["jeu"][:4] for x in q)}-{max(x["jeu"][:4] for x in q)}',
                         "exemples": [x["titre"][:110] for x in q[:3]]}
        out["pistes"][piste] = {"n": sum(v["n"] for v in bloc.values()), "couches": bloc}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    r = principal()
    print(r["questions_lues_hors_metaculus"])
    for p, v in r["pistes"].items():
        print(p, v["n"])
        for c, w in v["couches"].items():
            print("   ", c, w.get("n"), w.get("part_oui"), w.get("horizon_median_jours"), w.get("sources"))
