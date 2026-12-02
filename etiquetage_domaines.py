"""Étiquetage par grands domaines (preenregistrements/etiquetage-domaines.md, 2026-12-02, 21 h 50).

Voie 1 choisie par l'auteur (21 h 39) : simplifier la grille plutôt que l'outil. Les 71 compartiments de premier
niveau du lexique sont regroupés en 18 grands domaines, chacun décrit par une phrase (écrite avant tout calcul).
La mécanique (étiqueteur v2) propose des domaines et une famille ; le modèle de plongements lit le titre entier et
garde une proposition si elle figure parmi les 3 domaines (ou familles) les plus proches du titre. Aucun seuil appris.

    python etiquetage_domaines.py preparer   # ici
    python etiquetage_domaines.py calculer   # workflow GitHub
    python etiquetage_domaines.py noter
"""
from __future__ import annotations

import json
import os
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

D = Path("registre/index-prototype")
C = D / "domaines"
MODELE = os.environ.get("MODELE_CONTEXTE") or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
GRAINE = 20261214
RANG = 3

DOMAINES = {   # (description, compartiments de premier niveau)
    "politique_interieure": ("vie politique d'un pays : gouvernement, partis, élections, parlement, dirigeants élus",
                             ["politique-interieure", "partis-politiques", "dirigeants-elus", "elections-amerique-latine",
                              "liban-institutions"]),
    "politique_americaine": ("politique des États-Unis : Maison-Blanche, Congrès, élections américaines",
                             ["politique-americaine"]),
    "guerre_conflits": ("guerre, conflit armé, armée, frappes militaires, défense",
                        ["militaire", "guerre-levant", "russie-ukraine", "soudan", "securite-europeenne", "frontieres"]),
    "nucleaire": ("armes nucléaires, programme nucléaire, prolifération, risque radiologique",
                  ["iran-nucleaire", "non-proliferation", "nucleaire-radiologique"]),
    "relations_internationales": ("relations entre États, diplomatie, organisations internationales, rivalités "
                                  "entre puissances, affaires régionales",
                                  ["organisations-internationales", "rivalite-sino-americaine", "union-europeenne",
                                   "asie-du-nord-est", "asie-du-sud", "afrique-subsaharienne"]),
    "economie_entreprises": ("économie et entreprises : résultats, fusions, emploi, commerce, croissance",
                             ["economie-entreprises", "economie-chinoise"]),
    "finance_monnaie": ("finance et monnaie : banques, inflation, taux, dette, devises, cryptomonnaies, bourse",
                        ["crises-bancaires", "monnaie-pouvoir", "dette-emergents", "inflation-mondiale"]),
    "energie_ressources": ("énergie et matières premières : pétrole, gaz, électricité, minerais",
                           ["energie-mondiale", "minerais-critiques", "ormuz"]),
    "alimentation_agriculture": ("agriculture et alimentation : récoltes, céréales, prix alimentaires, faim",
                                 ["alimentation-mondiale"]),
    "climat_environnement": ("climat, météo extrême, catastrophes naturelles, environnement, eau, nature",
                             ["climat-extremes", "environnement-dechets", "biodiversite-sols", "biocenose",
                              "cycles-biogeochimiques", "eau-douce-potable", "eau-moyen-orient", "oceans-et-fleuves",
                              "relief-et-montagnes"]),
    "sante": ("santé : maladies, épidémies, médecine, médicaments, santé mentale",
              ["epidemies", "corps-humain", "psyche"]),
    "sciences_technologies": ("sciences et technologies : intelligence artificielle, informatique, espace, recherche",
                              ["sciences-techniques", "soleil-espace"]),
    "numerique_medias": ("médias, réseaux sociaux, information, cybersécurité, surveillance",
                         ["information-cyber", "medias-diffusion", "reseaux-sociaux", "surveillance-espionnage"]),
    "justice_securite": ("justice, police, crime, corruption, sécurité publique",
                         ["securite-publique", "crime-organise", "corruption"]),
    "societe": ("société : droits, inégalités, pauvreté, migrations, démographie, famille, genre",
                ["societe-droits", "famille-genre", "classes-sociales", "plancher-social", "migrations-demographie",
                 "humain", "reseaux-humains"]),
    "religion_culture": ("religion, culture, histoire et mémoire", ["croyances-religions", "culture-memoire"]),
    "sport_competitions": ("sport, compétitions, prix et divertissement", ["competitions-culture"]),
    "transports_infrastructures": ("transports et infrastructures : routes, rail, aérien, maritime, villes, réseaux",
                                   ["reseaux-transport", "transports-villes", "infrastructures-critiques",
                                    "transport-maritime"]),
}
# hors domaines : « calendriers-echeances » (une échéance n'est pas un sujet), niveaux-de-base, observateur-mesure,
# à identifier, émetteur ; lieux (« espace: ») à part.
VERS_DOMAINE = {c: d for d, (_, cs) in DOMAINES.items() for c in cs}


def preparer() -> int:
    sys.path.insert(0, ".")
    from etiquetage_contexte import FAMILLES
    titres = {}
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            titres.setdefault(x["url"], x["titre"])
    deja = set()
    for f in ("etiquetage-echantillon.json", "etiquetage-echantillon-v2.json", "etiquetage-echantillon-v3.json",
              "contexte/test.json"):
        deja |= {a["titre"] for a in json.loads((D / f).read_text(encoding="utf-8"))}
    E = [json.loads(l) for l in (D / "etiquettes-v2.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    for e in E:
        e["domaines"] = sorted({VERS_DOMAINE[c.split(":")[0]] for c in e["compartiments"]
                                if c.split(":")[0] in VERS_DOMAINE})
    cand = [e for e in E if (e["domaines"] or e["famille"]) and titres[e["url"]] not in deja]
    tir = random.Random(GRAINE).sample(cand, 200)
    test = [{"n": i, "titre": titres[e["url"]], "domaine_site": e["domaine"], "domaines_proposes": e["domaines"],
             "famille_proposee": e["famille"]} for i, e in enumerate(tir, 1)]
    C.mkdir(parents=True, exist_ok=True)
    (C / "test.json").write_text(json.dumps(test, ensure_ascii=False, indent=0), encoding="utf-8")
    (C / "descriptions.json").write_text(json.dumps({"domaines": {d: v[0] for d, v in DOMAINES.items()},
                                                     "familles": FAMILLES}, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    n_d = sum(len(t["domaines_proposes"]) for t in test)
    print(f"{len(cand)} candidats ; test : 200 titres, {n_d} domaines proposés, "
          f"{sum(1 for t in test if t['famille_proposee'])} familles")
    return 0


def calculer() -> int:
    import numpy as np
    from sentence_transformers import SentenceTransformer
    test = json.loads((C / "test.json").read_text(encoding="utf-8"))
    desc = json.loads((C / "descriptions.json").read_text(encoding="utf-8"))
    m = SentenceTransformer(MODELE, device="cpu")
    t = m.encode([x["titre"] for x in test], normalize_embeddings=True, batch_size=64)
    out = {"modele": MODELE, "rang": RANG, "calcule_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
           "decisions": []}
    for cle, prop in (("domaines", lambda x: x["domaines_proposes"]),
                      ("familles", lambda x: [x["famille_proposee"]] if x["famille_proposee"] else [])):
        noms = list(desc[cle])
        v = m.encode([desc[cle][k] for k in noms], normalize_embeddings=True)
        S = t @ v.T
        for i, x in enumerate(test):
            ordre = [noms[j] for j in np.argsort(-S[i])]
            for p in prop(x):
                out["decisions"].append({"n": x["n"], "type": cle, "etiquette": p, "rang": ordre.index(p) + 1,
                                         "score": round(float(S[i][noms.index(p)]), 4),
                                         "garde": ordre.index(p) + 1 <= RANG, "trois_premiers": ordre[:3]})
    (C / "decisions.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(out["decisions"]), "décisions")
    return 0


def noter() -> int:
    J = {j["n"]: j for j in json.loads((C / "jugements.json").read_text(encoding="utf-8"))}
    R = json.loads((C / "decisions.json").read_text(encoding="utf-8"))
    ju = {}
    for n, j in J.items():
        for x in j["domaines"]:
            ju[(n, "domaines", x["domaine"])] = bool(x["juste"])
        if j.get("famille"):
            ju[(n, "familles", j["famille"]["famille"])] = bool(j["famille"]["juste"])
    res = {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "rang": R["rang"]}
    for ty in ("domaines", "familles"):
        P = [p for p in R["decisions"] if p["type"] == ty]
        tot = sum(ju[(p["n"], ty, p["etiquette"])] for p in P)
        for bras, garde in (("v2", lambda p: True), ("modele", lambda p: p["garde"])):
            g = [ju[(p["n"], ty, p["etiquette"])] for p in P if garde(p)]
            prec = sum(g) / len(g) if g else None
            part = sum(g) / tot if tot else None
            res[f"{bras}_{ty}"] = {"gardees": len(g), "justes": sum(g),
                                   "precision": round(prec, 4) if prec is not None else None,
                                   "part_des_justes_gardee": round(part, 4) if part is not None else None,
                                   "atteint": bool(prec is not None and part is not None and prec >= 0.85
                                                   and part >= 0.70)}
    (C / "resultat.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit({"preparer": preparer, "calculer": calculer, "noter": noter}[sys.argv[1]]())
