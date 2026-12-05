"""Fiches des familles de questions, étape B (2026-12-05, accord de l'auteur 20 h 39 - 20 h 42).

But (auteur, 20 h 32 - 20 h 36) : Metaculus pose la même FORME de question sur des sujets différents (biais du
questionneur) ; pour chaque famille, retenir ses formes récurrentes et les sources qui la tranchent, afin de
construire une brique de recherche par famille qui couvre n'importe quel sujet de cette forme. Pilote : « Marché, prix ».

Sans modèle, sans réseau. Corpus : questions Metaculus résolues (registre/jugement-questions.jsonl, un titre compte une
fois, questions combinées écartées) + questions ouvertes du bot (registre/questions-acteurs.jsonl). Pour chaque forme :
nombre de questions, part de « oui » (descriptive, biais du rédacteur), exemples. Les sources proposées sont des
PROPOSITIONS à valider par l'auteur ; on indique si un puits ou un flux existe déjà.
    uv run python mise_au_point/fiches_familles.py
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from familles_situation import COMBINAISON, familles  # noqa: E402

REG = RACINE / "registre"

# Formes par famille : (identifiant, libellé, motif sur le titre). Une question peut avoir plusieurs formes.
FORMES = {
    "marche_prix": [
        ("fin_annee_vs_debut", "Finira l'année plus haut qu'elle ne l'a commencée",
         r"(cerrar[aá].*m[aá]s (alt|baj)[oa]|close .* (higher|lower) than .* (start|began|open))"),
        ("seuil_a_date", "Sera au-dessus / au-dessous d'un seuil à une date",
         r"(at or (above|below)|above|below|exceed|less than|more than|greater than|under|over)\s.*\d"),
        ("record", "Nouveau record (plus haut historique)", r"(all-time high|record high|new high|r[eé]cord)"),
        ("krach", "Krach ou chute brutale", r"\b(crash|plunge|collapse|fall by|drop by)\b"),
        ("parite", "Parité de devises", r"(\b1 euro\b|parity|exchange rate|worth less than .* dollar)"),
    ],
    "election": [
        ("vainqueur", "Qui gagnera l'élection", r"\b(win|wins|ganar[aá]|elected|become)\b"),
        ("candidature", "Se présentera / annoncera sa candidature", r"\b(run for|announce|declare|candidacy|bid)\b"),
        ("referendum", "Référendum tenu ou adopté", r"\breferendum\b"),
        ("sondage", "Devant dans les sondages", r"\b(polls?|polling|encuestas|promedio)\b"),
        ("date_scrutin", "Élection anticipée, date du scrutin", r"\b(snap|early|before the next|called|dissol\w*)\b"),
    ],
    "conflit_escalade": [
        ("frappe", "Frappe ou attaque d'un pays sur un autre", r"\b(strike|strikes|attack|attacks|airstrike)\b"),
        ("troupes", "Troupes : envoi, retrait, mobilisation", r"\b(troops|withdraw\w*|mobili[sz]ation|deploy\w*)\b"),
        ("territoire", "Contrôle du territoire", r"\b(territory|control|capture|seize)\b"),
        ("nucleaire", "Essai ou usage nucléaire", r"\bnuclear\b"),
        ("cyber", "Cyberattaque attribuée", r"\bcyber"),
    ],
    "technologie_ia": [
        ("sortie_modele", "Sortie d'un modèle ou d'un produit", r"\b(release\w*|launch\w*|offer|available|availability)\b"),
        ("banc", "Score sur un banc d'essai", r"(benchmark|frontiermath|arc-agi|swe-bench|elo|score|rendimiento)"),
        ("incident", "Incident ou mésusage de l'IA", r"\b(incident|unauthori[sz]ed|hack\w*|deepfake|offline)\b"),
        ("entreprise", "Annonce d'une entreprise (OpenAI, Starlink…)", r"\b(openai|anthropic|google|starlink|nvidia|meta)\b"),
    ],
    "autorisation_reglementaire": [
        ("agence", "Décision d'une agence (FDA, FAA…)", r"\b(fda|faa|ema|approv\w*|authori[sz]\w*|bla|nda)\b"),
        ("regle", "Règle rendue obligatoire, interdite ou levée", r"\b(mandatory|ban\w*|barred|phase out|restrict\w*|revoke|suspend)\b"),
        ("loi", "Texte adopté par un parlement", r"\b(legislation|bill|chamber|congress|parliament|law)\b"),
    ],
}

SOURCES = {   # proposition (Claude), à valider par l'auteur ; « puits » = déjà dans alphabet_puits.CATALOGUE
    "marche_prix": [("FRED (taux, indices, matières premières)", "puits fred"),
                    ("Trésor américain, courbe des taux quotidienne", "puits tresor"),
                    ("BCE, taux de référence des devises", "puits bce"),
                    ("cours officiels des places boursières", "puits cours_officiel (à vérifier par actif)"),
                    ("bitcoin et cryptos : cours publics (ex. API Coinbase)", "à ajouter"),
                    ("immobilier : ONS (Royaume-Uni), Case-Shiller (FRED)", "en partie (FRED)")],
    "election": [("résultats officiels (commissions électorales)", "à ajouter par pays"),
                 ("agrégats de sondages publics (Wikipédia par élection)", "puits wikipedia"),
                 ("dépôts de candidature américains (FEC)", "puits fec")],
    "conflit_escalade": [("UCDP (événements)", "puits ucdp"), ("ISW, cartes du front", "puits front_ukraine"),
                         ("GeoConfirmed", "puits geoconfirmed"), ("alertes Israël, Ukraine", "puits alertes_*")],
    "technologie_ia": [("Epoch AI : modèles et bancs", "puits epoch_modeles, epoch_benchmarks"),
                       ("notes de version des laboratoires", "décidé le 24/11, à brancher"),
                       ("classements publics (LMArena, METR)", "à ajouter")],
    "autorisation_reglementaire": [("Federal Register", "puits federal_register"),
                                   ("FDA : calendrier et décisions (openFDA)", "à ajouter"),
                                   ("Congress.gov : étapes des textes", "à ajouter")],
}


def corpus() -> list[dict]:
    qs = {}
    for l in open(REG / "jugement-questions.jsonl", encoding="utf-8"):
        d = json.loads(l)
        if d.get("source") == "metaculus" and not d["titre"].startswith(COMBINAISON):
            qs[d["titre"].strip()] = {"titre": d["titre"].strip(), "issue": d.get("issue"), "ouverte": False}
    p = REG / "questions-acteurs.jsonl"
    if p.exists():
        for l in p.read_text(encoding="utf-8").splitlines():
            d = json.loads(l)
            qs.setdefault(d["titre"].strip(), {"titre": d["titre"].strip(), "issue": None, "ouverte": True,
                                               "sources_modele": d.get("sources") or []})
    return list(qs.values())


def principal() -> int:
    qs = corpus()
    sortie = {"date": "2026-12-05", "questions": len(qs), "familles": {}}
    for fam, formes in FORMES.items():
        dans = [q for q in qs if (familles(q["titre"]) or [""])[0] == fam]
        fiche = {"n": len(dans), "ouvertes": sum(q["ouverte"] for q in dans), "formes": [], "sans_forme": [],
                 "sources_proposees": [{"source": s, "etat": e} for s, e in SOURCES.get(fam, [])],
                 "sources_citees_par_le_modele": sorted({s for q in dans for s in q.get("sources_modele", [])})}
        vues = set()
        for ident, lib, motif in formes:
            m = [q for q in dans if re.search(motif, q["titre"], re.I)]
            vues |= {q["titre"] for q in m}
            ju = [int(q["issue"]) for q in m if str(q["issue"]) in ("0", "1")]
            fiche["formes"].append({"forme": ident, "libelle": lib, "n": len(m),
                                    "oui": f"{sum(ju)}/{len(ju)}" if ju else "—",
                                    "exemples": [q["titre"][:120] for q in m[:3]]})
        fiche["sans_forme"] = [q["titre"][:120] for q in dans if q["titre"] not in vues]
        sortie["familles"][fam] = fiche
    (REG / "fiches-familles.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for fam, f in sortie["familles"].items():
        print(f"\n== {fam} : {f['n']} questions ({f['ouvertes']} ouvertes)")
        for x in f["formes"]:
            print(f"  {x['n']:3d}  oui {x['oui']:>6}  {x['libelle']}")
        print(f"  sans forme : {len(f['sans_forme'])}", f["sans_forme"][:6])
    return 0


if __name__ == "__main__":
    sys.exit(principal())
