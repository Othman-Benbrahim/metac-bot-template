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


def noter(C: Path = C) -> int:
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


# --------------------------------------------------------------------------- version 2 (2026-12-02, 21 h 55)
# preenregistrements/etiquetage-domaines.md, « version 2 ». D'après les erreurs du premier passage (développement) :
# descriptions concrètes, en français et en anglais (la plupart des titres sont en anglais), plusieurs formulations
# par domaine ; score d'un domaine = meilleure similarité parmi ses formulations. Domaines : rang ≤ 3 (inchangé).
# Familles : rang 1 seulement.
DESCRIPTIONS_V2 = {
    "politique_interieure": [
        "vie politique d'un pays : gouvernement, ministres, partis, parlement, élections, opposition",
        "national politics: government, prime minister, parties, parliament, elections, opposition",
        "un dirigeant politique, un parti ou un gouvernement prend une décision ou fait face à une crise politique"],
    "politique_americaine": [
        "politique des États-Unis : Trump, Maison-Blanche, Congrès, Sénat, républicains, démocrates",
        "US politics: the White House, Congress, the Senate, Republicans, Democrats, US elections"],
    "guerre_conflits": [
        "guerre, conflit armé, combats, frappes, drones, missiles, armée, cessez-le-feu",
        "war and armed conflict: strikes, attacks, troops, drones, missiles, military, ceasefire, Gaza, Ukraine"],
    "nucleaire": [
        "armes nucléaires, programme nucléaire militaire, enrichissement d'uranium, centrales nucléaires",
        "nuclear weapons, nuclear programme, uranium enrichment, nuclear power plants"],
    "relations_internationales": [
        "relations entre pays : diplomatie, sommets, accords, sanctions, ambassadeurs, ONU, Union européenne",
        "international relations: diplomacy, summits, foreign ministers, treaties, sanctions, United Nations, EU"],
    "economie_entreprises": [
        "entreprises : une société, ses produits, ses résultats, son patron, ses ventes, ses usines, ses contrats",
        "a company and its business: Nvidia, Meta, Volkswagen, earnings, revenue, CEO, products, deals, layoffs",
        "économie : croissance, emploi, salaires, commerce, industrie, consommation"],
    "finance_monnaie": [
        "finance : bourse, actions, cours, investisseurs, banques, taux d'intérêt, inflation, dette, monnaies",
        "markets and finance: stocks, shares, investors, banks, interest rates, the Fed, bonds, bitcoin, currencies"],
    "energie_ressources": [
        "énergie et matières premières : pétrole, gaz, électricité, batteries, mines, lithium, détroit d'Ormuz",
        "energy and commodities: oil, gas, power grid, electricity, batteries, mining, lithium, tankers"],
    "alimentation_agriculture": [
        "agriculture et alimentation : récoltes, blé, maïs, riz, prix alimentaires, faim, élevage",
        "agriculture and food: crops, grain, wheat, corn, food prices, hunger, farmers, livestock"],
    "climat_environnement": [
        "climat, météo extrême, tempêtes, inondations, sécheresse, séismes, pollution, nature, réchauffement",
        "climate and environment: extreme weather, storms, floods, drought, earthquakes, pollution, global warming"],
    "sante": [
        "santé : maladies, épidémies, virus, hôpitaux, médicaments, vaccins, médecine",
        "health: disease, outbreak, virus, hospitals, drugs, vaccines, medicine, patients"],
    "sciences_technologies": [
        "intelligence artificielle, puces électroniques, logiciels, recherche scientifique, espace, fusées",
        "AI, artificial intelligence models, chips, software, science research, space, rockets, satellites"],
    "numerique_medias": [
        "médias et réseaux sociaux : télévision, journalistes, presse, plateformes, désinformation, piratage",
        "media and social networks: TV, journalists, press, social media platforms, disinformation, cyberattack"],
    "justice_securite": [
        "justice et police : procès, tribunal, enquête, arrestation, inculpation, crime, corruption, fraude",
        "justice and crime: court, trial, investigation, police, arrest, indictment, fraud, corruption"],
    "societe": [
        "société : droits, inégalités, pauvreté, logement, migrations, femmes, minorités, éducation",
        "society: rights, inequality, poverty, housing, migrants, women, minorities, education, protests"],
    "religion_culture": [
        "religion, culture, livres, cinéma, musique, histoire, patrimoine, mémoire",
        "religion and culture: church, faith, books, films, music, history, heritage"],
    "sport_competitions": [
        "sport et compétitions : football, Coupe du monde, matchs, tournois, équipes, joueurs",
        "sports: football, World Cup, FIFA, match, tournament, team, players, league"],
    "transports_infrastructures": [
        "transports et infrastructures : voitures, trains, avions, navires, routes, ports, voitures électriques",
        "transport and infrastructure: cars, electric vehicles, trains, airlines, ships, shipping, roads, ports"],
}
RANG_DOMAINES, RANG_FAMILLES = 3, 1
GRAINE_V2 = 20261215
C2 = D / "domaines-v2"


def preparer_v2() -> int:
    sys.path.insert(0, ".")
    from etiquetage_contexte import FAMILLES
    titres = {}
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            titres.setdefault(x["url"], x["titre"])
    deja = set()
    for f in ("etiquetage-echantillon.json", "etiquetage-echantillon-v2.json", "etiquetage-echantillon-v3.json",
              "contexte/test.json", "domaines/test.json"):
        deja |= {a["titre"] for a in json.loads((D / f).read_text(encoding="utf-8"))}
    E = [json.loads(l) for l in (D / "etiquettes-v2.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    for e in E:
        e["domaines"] = sorted({VERS_DOMAINE[c.split(":")[0]] for c in e["compartiments"]
                                if c.split(":")[0] in VERS_DOMAINE})
    cand = [e for e in E if (e["domaines"] or e["famille"]) and titres[e["url"]] not in deja]
    tir = random.Random(GRAINE_V2).sample(cand, 200)
    test = [{"n": i, "titre": titres[e["url"]], "domaine_site": e["domaine"], "domaines_proposes": e["domaines"],
             "famille_proposee": e["famille"]} for i, e in enumerate(tir, 1)]
    C2.mkdir(parents=True, exist_ok=True)
    (C2 / "test.json").write_text(json.dumps(test, ensure_ascii=False, indent=0), encoding="utf-8")
    (C2 / "descriptions.json").write_text(json.dumps({"domaines": DESCRIPTIONS_V2,
                                                      "familles": {k: [v] for k, v in FAMILLES.items()}},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"test v2 : 200 titres, {sum(len(t['domaines_proposes']) for t in test)} domaines proposés, "
          f"{sum(1 for t in test if t['famille_proposee'])} familles")
    return 0


def calculer_v2() -> int:
    import numpy as np
    from sentence_transformers import SentenceTransformer
    test = json.loads((C2 / "test.json").read_text(encoding="utf-8"))
    desc = json.loads((C2 / "descriptions.json").read_text(encoding="utf-8"))
    m = SentenceTransformer(MODELE, device="cpu")
    t = m.encode([x["titre"] for x in test], normalize_embeddings=True, batch_size=64)
    out = {"modele": MODELE, "rang": {"domaines": RANG_DOMAINES, "familles": RANG_FAMILLES},
           "calcule_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "decisions": []}
    for cle, prop, rang in (("domaines", lambda x: x["domaines_proposes"], RANG_DOMAINES),
                            ("familles", lambda x: [x["famille_proposee"]] if x["famille_proposee"] else [],
                             RANG_FAMILLES)):
        noms = list(desc[cle])
        S = np.stack([(t @ m.encode(desc[cle][k], normalize_embeddings=True).T).max(1) for k in noms], 1)
        for i, x in enumerate(test):
            ordre = [noms[j] for j in np.argsort(-S[i])]
            for p in prop(x):
                r = ordre.index(p) + 1
                out["decisions"].append({"n": x["n"], "type": cle, "etiquette": p, "rang": r,
                                         "score": round(float(S[i][noms.index(p)]), 4), "garde": r <= rang,
                                         "trois_premiers": ordre[:3]})
    (C2 / "decisions.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(out["decisions"]), "décisions")
    return 0


# --------------------------------------------------------------------------- étape 3 (2026-12-02, 22 h) : profils
# preenregistrements/profils-sources.md. Étiqueteur retenu (voie 1, auteur 21 h 54) : version 2 (domaines rang ≤ 3,
# familles rang 1), appliqué à tous les titres où la mécanique propose quelque chose.
P = D / "profils"


def calculer_tout() -> int:
    import numpy as np
    from sentence_transformers import SentenceTransformer
    titres = {}
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            titres.setdefault(x["url"], x["titre"])
    E = [json.loads(l) for l in (D / "etiquettes-v2.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    for e in E:
        e["prop_d"] = sorted({VERS_DOMAINE[c.split(":")[0]] for c in e["compartiments"]
                              if c.split(":")[0] in VERS_DOMAINE})
    E = [e for e in E if e["prop_d"] or e["famille"]]
    desc = json.loads((C2 / "descriptions.json").read_text(encoding="utf-8"))
    m = SentenceTransformer(MODELE, device="cpu")
    t = m.encode([titres[e["url"]] for e in E], normalize_embeddings=True, batch_size=128, show_progress_bar=False)
    rangs = {}
    for cle in ("domaines", "familles"):
        noms = list(desc[cle])
        S = np.stack([(t @ m.encode(desc[cle][k], normalize_embeddings=True).T).max(1) for k in noms], 1)
        ordre = np.argsort(-S, 1)
        rangs[cle] = (noms, {n: i for i, n in enumerate(noms)}, np.argsort(ordre, 1) + 1)
    P.mkdir(parents=True, exist_ok=True)
    nd = nf = 0
    with (P / "etiquettes-domaines.jsonl").open("w", encoding="utf-8") as f:
        for i, e in enumerate(E):
            nmd, idd, rd = rangs["domaines"]
            nmf, idf, rf = rangs["familles"]
            dom = [d for d in e["prop_d"] if rd[i][idd[d]] <= RANG_DOMAINES]
            fam = e["famille"] if e["famille"] and rf[i][idf[e["famille"]]] <= RANG_FAMILLES else None
            nd += bool(dom); nf += bool(fam)
            f.write(json.dumps({"url": e["url"], "site": e["domaine"], "domaines": dom, "famille": fam,
                                "lieux": [c for c in e["compartiments"] if c.startswith("espace:")]},
                               ensure_ascii=False) + "\n")
    print(f"{len(E)} titres proposés ; avec domaine gardé {nd} ; avec famille gardée {nf}")
    return 0


MIN_TITRES_SITE, MIN_TITRES_CASE, TOP, LEURRES = 30, 10, 10, 5
GRAINE_PROFILS = 20261216


def profils(P: Path = P, fichier: str = "etiquettes-domaines.jsonl", min_site: int = None, min_case: int = None) -> int:
    from collections import Counter, defaultdict
    min_site = min_site or MIN_TITRES_SITE
    min_case = min_case or MIN_TITRES_CASE
    L = [json.loads(l) for l in (P / fichier).read_text(encoding="utf-8").splitlines() if l.strip()]
    n_site = Counter(x["site"] for x in L if x["domaines"] or x["famille"])
    cases = defaultdict(Counter)
    for x in L:
        for d in x["domaines"]:
            cases[("domaine", d)][x["site"]] += 1
        if x["famille"]:
            cases[("famille", x["famille"])][x["site"]] += 1
    out = {}
    for (ty, k), c in sorted(cases.items()):
        elig = [s for s in n_site if n_site[s] >= min_site]
        part = {s: c[s] / n_site[s] for s in elig}
        top = sorted([s for s in elig if c[s] >= min_case], key=lambda s: (-part[s], s))[:TOP]
        out[f"{ty}:{k}"] = {"top": [{"site": s, "part": round(part[s], 3), "titres": c[s]} for s in top],
                            "sites_eligibles": len(elig)}
    (P / "profils.json").write_text(json.dumps({"sites": dict(n_site.most_common()), "cases": out},
                                               ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(n_site)} sites ; {sum(1 for v in n_site.values() if v >= min_site)} avec au moins "
          f"{min_site} titres étiquetés ; cases avec au moins 5 sources : "
          f"{sum(1 for v in out.values() if len(v['top']) >= 5)} / {len(out)}")
    return 0


def controle(P: Path = P, graine: int = GRAINE_PROFILS, min_site: int = None) -> int:
    """Fichier aveugle : pour chaque case (domaine ou famille) ayant au moins 5 sources, ses sources de tête mêlées à
    LEURRES sources tirées au hasard parmi les sites éligibles ; 3 titres du site tirés au hasard (sans regarder les
    étiquettes) pour aider à le reconnaître."""
    R = json.loads((P / "profils.json").read_text(encoding="utf-8"))
    titres_site = {}
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            titres_site.setdefault(x["domaine"], []).append(x["titre"])
    elig = sorted(s for s, n in R["sites"].items() if n >= (min_site or MIN_TITRES_SITE))
    h = random.Random(graine)
    av, cles = [], []
    for case, v in sorted(R["cases"].items()):
        top = [x["site"] for x in v["top"]]
        if len(top) < 5:
            continue
        leurres = h.sample([s for s in elig if s not in top], LEURRES)
        lot = [(s, "tete") for s in top] + [(s, "leurre") for s in leurres]
        h.shuffle(lot)
        for s, role in lot:
            ex = h.sample(titres_site.get(s, []), min(3, len(titres_site.get(s, []))))
            av.append({"i": len(av) + 1, "case": case, "site": s, "exemples": ex})
            cles.append({"i": len(cles) + 1, "role": role})
    (P / "controle-aveugle.json").write_text(json.dumps(av, ensure_ascii=False, indent=0), encoding="utf-8")
    (P / "controle-cles.json").write_text(json.dumps(cles, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(av)} paires (case, site) à juger ; {len({a['case'] for a in av})} cases")
    return 0


def noter_profils(P: Path = P) -> int:
    from collections import defaultdict
    J = {j["i"]: j for j in json.loads((P / "controle-jugements.json").read_text(encoding="utf-8"))}
    K = {k["i"]: k["role"] for k in json.loads((P / "controle-cles.json").read_text(encoding="utf-8"))}
    A = {a["i"]: a for a in json.loads((P / "controle-aveugle.json").read_text(encoding="utf-8"))}
    par = defaultdict(lambda: {"tete": [], "leurre": []})
    for i, a in A.items():
        par[a["case"]][K[i]].append(bool(J[i]["pertinente"]))
    cases = {c: {"tete": round(sum(v["tete"]) / len(v["tete"]), 3), "leurres": round(sum(v["leurre"]) / len(v["leurre"]), 3),
                 "n_tete": len(v["tete"])} for c, v in sorted(par.items())}
    ok = [c for c, v in cases.items() if v["tete"] >= 0.8]
    tete = [x for v in par.values() for x in v["tete"]]
    leur = [x for v in par.values() for x in v["leurre"]]
    res = {"cases": cases, "cases_tete_80": len(ok), "n_cases": len(cases),
           "tete_global": round(sum(tete) / len(tete), 4), "leurres_global": round(sum(leur) / len(leur), 4),
           "passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes")}
    res["atteint"] = res["cases_tete_80"] >= 0.75 * res["n_cases"] and res["tete_global"] >= res["leurres_global"] + 0.3
    (P / "controle-resultat.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


# --------------------------------------------------------------------------- couverture (2026-12-03, 7 h 30)
# preenregistrements/profils-sources.md, « version 2 ». Le modèle lit TOUS les titres de l'index (même ceux où la
# mécanique ne propose rien) et donne à chacun son domaine le plus proche et sa famille la plus proche. Profils plus
# exigeants sur le volume : site d'au moins 100 titres, au moins 30 titres dans la case.
P3 = D / "profils-v2"
MIN_SITE_V2, MIN_CASE_V2, GRAINE_PROFILS_V2 = 100, 30, 20261217


def calculer_couverture() -> int:
    import numpy as np
    from sentence_transformers import SentenceTransformer
    sys.path.insert(0, ".")
    from index_recherche import normaliser, titre_valable
    vus, T, vus_t = set(), [], set()
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            cle = normaliser(x["titre"])
            if x["url"] not in vus and cle not in vus_t and titre_valable(x["titre"]):   # même nettoyage que l'index v2
                vus_t.add(cle)
                vus.add(x["url"])
                T.append(x)
    desc = json.loads((C2 / "descriptions.json").read_text(encoding="utf-8"))
    m = SentenceTransformer(MODELE, device="cpu")
    V = {cle: (list(desc[cle]), [m.encode(desc[cle][k], normalize_embeddings=True) for k in desc[cle]])
         for cle in ("domaines", "familles")}
    P3.mkdir(parents=True, exist_ok=True)
    with (P3 / "etiquettes.jsonl").open("w", encoding="utf-8") as f:
        for a in range(0, len(T), 4096):
            lot = T[a:a + 4096]
            t = m.encode([x["titre"][:300] for x in lot], normalize_embeddings=True, batch_size=128,
                         show_progress_bar=False)
            res = {}
            for cle, (noms, vs) in V.items():
                S = np.stack([(t @ v.T).max(1) for v in vs], 1)
                res[cle] = ([noms[j] for j in S.argmax(1)], S.max(1))
            for i, x in enumerate(lot):
                f.write(json.dumps({"url": x["url"], "site": x["domaine"], "domaines": [res["domaines"][0][i]],
                                    "famille": res["familles"][0][i], "sim": round(float(res["domaines"][1][i]), 3)},
                                   ensure_ascii=False) + "\n")
            print(f"{a + len(lot)} / {len(T)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit({"preparer": preparer, "calculer": calculer, "noter": noter, "preparer_v2": preparer_v2,
                     "calculer_v2": calculer_v2, "noter_v2": lambda: noter(C2), "calculer_tout": calculer_tout,
                     "profils": profils, "controle": controle, "noter_profils": noter_profils,
                     "calculer_couverture": calculer_couverture,
                     "profils_v2": lambda: profils(P3, "etiquettes.jsonl", MIN_SITE_V2, MIN_CASE_V2),
                     "controle_v2": lambda: controle(P3, GRAINE_PROFILS_V2, MIN_SITE_V2),
                     "noter_profils_v2": lambda: noter_profils(P3)}[sys.argv[1]]())
