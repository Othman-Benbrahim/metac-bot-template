"""Inventaire des hypothèses testées (2026-12-06, 17 h 06, accord de l'auteur) : base de la « carte des mécanismes ».

Chaque préenregistrement (preenregistrements/*.md) devient une hypothèse avec :
- un STATUT strict : non_verifiee, en_test, validee_test, validee_metaculus, rejetee, sans_verdict (clos sans
  conclusion, en sommeil ou caduc) ; « regle » pour les règles et procédures de mesure, qui ne sont pas des hypothèses ;
- EN_SERVICE : le mécanisme est réellement posté sur Metaculus (lu dans le code du bot, alphabet_bot.py et
  dossier_interne.py) ; « validee_metaculus » reste vide tant qu'aucun effet n'est établi sur les prévisions postées ;
- la BRANCHE de la carte : « methodes/… » (le bot lui-même) ou « domaine/… » (un thème de la carte) ;
- la SOURCE qui justifie le statut, et « a_verifier » quand aucun verdict n'a été trouvé (statut alors provisoire).
Sources des statuts : essais.ESSAIS (registre des essais, fiable) puis STATUTS ci-dessous (lu dans les verdicts des
préenregistrements et les décisions de l'auteur). À valider par l'auteur ; ses corrections vont dans STATUTS.
    uv run python hypotheses.py      # écrit registre/hypotheses.json (public)
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

SORTIE = Path("registre/hypotheses.json")
LIBELLES = {"non_verifiee": "non vérifiée", "en_test": "en test", "validee_test": "validée en test",
            "validee_metaculus": "validée sur Metaculus", "rejetee": "rejetée", "sans_verdict": "close sans verdict",
            "regle": "règle ou mesure"}

# Mécanismes postés (alphabet_bot.py, commentaires datés des décisions de l'auteur ; dossier_interne.PERF).
EN_SERVICE = {"m-officiel", "seuils-de-prix-calibrage", "seuils-de-prix-wti", "duel-tennis", "candidat-parmi-n",
              "elo-competitions", "banque-centrale", "accords", "accords-guerre", "accords-cessez", "accords-etats",
              "accords-mid", "accords-autres", "rencontres", "sommets-otan", "justice", "sondes-ecosysteme",
              "dossier-interne", "garde-fou-assurance", "recherche-sans-verdict", "traduction-regles",
              "fourchettes-de-prix", "indicateurs-lents", "inflation-tokyo", "resultats-entreprises",
              "series-a-une-date", "regle-evenements-comptes", "capture-recherche", "keenable-ombre"}

# (statut, détail) pour les préenregistrements absents du registre des essais. None = rien trouvé (à vérifier).
STATUTS = {
    "accord-lecteur": ("regle", "mesure : lecteur stable (κ 0,772), lecture commune (0,577)"), "accords-requis": ("rejetee", "plan B des acteurs de veto : sens contraire, clos"),
    "acteurs-de-veto": ("rejetee", "essai clos le 20/11, rien d'adopté"),
    "agregation-bras-a": ("en_test", "médiane de trois tirages du bras A, en ombre"),
    "alarme-nuisance": ("regle", "alarme de suivi : appel à regarder, l'auteur décide"), "annonces": ("rejetee", "non branchée : pire sur 2026"),
    "attention-mesure": ("sans_verdict", "suspendu ; tendance de l'attention close par ailleurs"),
    "b-notation": ("non_verifiee", "brouillon validé, pas encore passé"),
    "baisse-temps-bot": ("non_verifiee", "script prêt, non lancé"),
    "banque-centrale": ("validee_test", "inertie de la Fed : 0,469 contre 0,663 sur 47 questions"),
    "briefs-recoupement-etage3": ("en_test", "collecte en cours jusqu'à la date d'arrêt fixée"),
    "brique-conflit-prospective": ("en_test", "conditions réelles, verdict à venir"),
    "briques-ciblees": ("en_test", "mesure prévue à partir du 4 janvier 2027"),
    "calendrier-etapes": ("rejetee", "calendrier non tenu, non retenu"),
    "calibration-platt": ("en_test", "test unique à 100 questions binaires résolues (une dizaine aujourd'hui)"), "candidat-parmi-n": ("validee_test", "confirmé une fois sur les questions de 2026"),
    "cartes-ancrees": ("rejetee", "pas d'ancrage dans le bot (18/11)"),
    "cartes-candidates-ombre": ("en_test", "cinq cartes candidates en ombre"),
    "choix-multiple-ancre-uniforme": ("en_test", "suivi séquentiel, peu de questions"),
    "classe-par-fiche": ("rejetee", "critère non atteint (F − B = +0,003)"), "comptes-cumules": ("rejetee", "critère non atteint, fourchettes trop larges"),
    "conflit-pays-mois": ("rejetee", "non atteint, la matrice d'enchaînements reste la référence"),
    "contagion-complexe-manifestations": ("sans_verdict", "non tranché : la forme attendue, mais trop d'incertitude (25/11)"),
    "contexte-par-regime": ("non_verifiee", "brouillon de conception"),
    "cotes-ombre": ("regle", "cotes relevées en ombre, jamais en entrée"),
    "couche-ecosysteme": ("rejetee", "bon sens avant 2026, contresens en 2026 ; non branchée"), "couche-ecosysteme-objet": ("rejetee", "échec plus net sur 2026"),
    "couverture-alphabet": ("rejetee", "couverture sous 60 % et κ sous 0,2 : il manque des pièces (compétition, intention…)"), "couverture-numerique": ("en_test", "en attente : moins de 30 questions résolues"),
    "dossier-interne": ("validee_test", "juge informé, en service depuis le 24/11"),
    "duel-tennis": ("validee_test", "l'Elo gagne le duel (ATP 12/16, WTA 10/16) ; brique tennis branchée"), "elo-competitions": ("validee_test", "« un parmi N » avec saillance, confirmé une fois"),
    "epidemies-rougeole": ("rejetee", "ne bat pas la référence, non retenue"),
    "etiquetage-contexte": ("rejetee", "critère non atteint"), "etiquetage-domaines": ("rejetee", "critère non atteint"),
    "etiquetage-index": ("rejetee", "critère non atteint"), "filtre-bruit": ("rejetee", "critère non atteint"),
    "football-championnats": ("validee_test", "critère atteint : l'Elo apporte un gain net"),
    "fourchettes-de-prix": ("validee_test", "critère atteint de justesse (FRED, actions)"),
    "fourchettes-queues-epaisses": ("rejetee", "non atteint, le log-normal reste en service"),
    "fourchettes-recalage-continu": ("rejetee", "piste close"),
    "garde-fou-assurance": ("en_test", "mesure d'urgence en service, verdict à 10 puis 30 déclenchements"),
    "gjp-temps-qui-passe": ("validee_test", "critère atteint sur le GJP (−0,041) : candidate, à tester sur nos questions"), "gpr-queues-petrole": ("rejetee", "critère non atteint, piste close"),
    "index-prototype": ("validee_test", "critère atteint par la complémentarité seulement"),
    "index-v3": ("validee_test", "critère atteint par la complémentarité seulement"),
    "indicateurs-lents": ("validee_test", "critère atteint"), "indice-lecture": ("rejetee", "l'indice nuit"),
    "inflation-tokyo": ("validee_test", "critère atteint"), "jackisch-confiance": ("rejetee", "critère non atteint"),
    "journal-cadre": ("en_test", "suivi séquentiel sur le journal d'ombre"), "justice": ("validee_test", "0,226 contre 0,815 (n = 2)"),
    "kalman-indicateurs": ("rejetee", "non adopté : Kalman 7 % moins bon (CRPS), intervalle au-dessus de 0"), "lecture-mecanique-distillation": ("rejetee", "non atteint pour les quatre champs"),
    "lecture-regles-famille1": ("rejetee", "critère non atteint sur la date limite"),
    "lecture-reprise-seuil-echeance": ("rejetee", "non atteint, piste « règles » close"),
    "lecture-seuils-famille1": ("rejetee", "non atteint, de peu"),
    "lecture-syntaxe": ("rejetee", "close pour les marchés seulement"), "lecture-v3": ("sans_verdict", "abandonnée le 6/12 (décision de l'auteur, 17 h 39) : contraire à la règle ForecastBench du 6 décembre"),
    "maintien-crise": ("rejetee", "signal de crise non retenu (la brique du maintien, elle, est en service)"),
    "meilleur-modele-ia": ("non_verifiee", "brouillon"), "modeles-ia": ("rejetee", "accélération de 2026 manquée, non branchée"), "modeles-ia-recent": ("rejetee", "ensemble cassé, non branchée"),
    "position-ecosysteme": ("rejetee", "critère non atteint"), "produits": ("rejetee", "non branchée : moins bien que la référence"),
    "profils-sources": ("rejetee", "critère non atteint"), "psychometrie-alphabet": ("rejetee", "aucune carte démontrée (42 cases, dont 17 trop petites)"),
    "questionneur-delai": ("rejetee", "le temps restant seul n'apporte rien"),
    "recherche-sans-verdict": ("validee_test", "décision de l'auteur après Palisades, relue ; jugé par son effet"),
    "reciprocite-dyades": ("rejetee", "la réciprocité ne se voit pas à une semaine"), "reclassement-notes": ("sans_verdict", "3 recherches mesurables, non concluant"),
    "reclassement-question-continu": ("en_test", "protocole permanent, champion contre challenger"),
    "reflexion-reduite": ("rejetee", "non-infériorité non établie"), "registre-briques": ("validee_test", "seuil valide (quotidien, h ≤ 7 j) ; course non tranchée ; en ombre"),
    "rencontres": ("validee_test", "0,151 contre 0,312 (n = 4)"), "reseau-propagation": ("rejetee", "non adopté : P − I = +0,013, intervalle [−0,005 ; +0,028]"),
    "resultats-entreprises": ("validee_test", "critère atteint sur les entreprises jamais vues"),
    "series-a-une-date": ("validee_test", "atteint sur une partie des séries (Grand Lac Salé), non sur d'autres"),
    "seuil-statistique": ("rejetee", "non retenue"), "seuil-statistique-commun": ("rejetee", "non retenue"),
    "seuil-test-reference": ("rejetee", "non retenue"), "seuils-agro": ("validee_test", "6/12 : confirmé pour le maïs (Iowa, ρ −0,51 [−0,75 ; −0,14]) ; non confirmé pour le blé (Kansas, Pendjab) ; rien dans le bot"),
    "seuils-de-prix-actions": ("rejetee", "critère non atteint sur les actions"),
    "seuils-de-prix-calibrage": ("validee_test", "−0,206 contre le taux de base, 138 questions"),
    "seuils-de-prix-reference": ("regle", "référence avant tout mécanisme"),
    "seuils-de-prix-wti": ("validee_test", "−0,298, intervalle sous zéro"),
    "silence-a-refaire": ("non_verifiee", "brouillon, à refaire avec B corrigé"),
    "sommets-otan": ("validee_test", "0,020 contre 1,319 (n = 2)"),
    "sondes-ecosysteme": ("en_test", "en service, règle d'arrêt par e-valeurs"), "sources-hors-cadre": ("en_test", "collectes en ombre"),
    "structure-arbre": ("rejetee", "aucun lien stable entre les notes et l'issue (~120 questions)"), "taille-mises-a-jour-m": ("rejetee", "critère non atteint"),
    "taux-base-famille-horizon": ("rejetee", "à peine mieux qu'une pièce"),
    "taux-execution-annonces": ("rejetee", "résultat non retenu"), "telegram-metadonnees": ("en_test", "jugement quand 90 jours d'issues seront connus"),
    "traduction-regles": ("validee_test", "ADOPTÉ (21/11), relance confirmée"), "veille-anticipee": ("en_test", "point prévu vers le 24 décembre (4 semaines d'historique)"),
    "verification-relations": ("sans_verdict", "1 relation vérifiée sur 226 : séries trop rares pour trancher"), "accords": ("validee_test", "brique « accords », découpage matriochka"),
    "accords-guerre": ("validee_test", "accords selon l'état de la guerre"),
    "accords-cessez": ("validee_test", "cessez-le-feu : 0,553 contre 0,707"),
    "accords-etats": ("validee_test", "cessez-le-feu entre États (COW)"), "accords-mid": ("validee_test", "tenue : 0,719 contre 0,857"),
    "accords-autres": ("validee_test", "autres accords : 0,425 contre 0,475"),
    "capture-recherche": ("regle", "capture en direct de ce que lit le bot"), "keenable-ombre": ("en_test", "Keenable en ombre"),
    "fuite-recherche": ("regle", "mesure de la fuite des recherches rétrospectives"),
    "puits-fait-decisif": ("regle", "mesure descriptive, sans seuil"),
    "cadre-methodologique": ("regle", "cadre du 20/11"), "regle-adoption": ("regle", "règle d'adoption commune"),
    "regle-mise-au-point-confirmation": ("regle", "mise au point et confirmation séparées"),
    "catalogue-mecanismes": ("regle", "catalogue des mécanismes"), "erreur-b-acled-2026-11-15": ("regle", "constat d'erreur"),
}

# Branche de la carte, par mots du nom (le premier qui correspond) ; à corriger par l'auteur.
BRANCHES = [
    (r"^(regle|cadre|catalogue|erreur|fuite|puits|capture|cotes-ombre|seuils-de-prix-reference)", "methodes/regles-et-mesures"),
    (r"(etiquetage|index|filtre|reclassement|briques-ciblees|keenable|gdelt-complement|recherche|profils-sources|sources-hors|veille)", "methodes/recherche-et-sources"),
    (r"(lecture|indice-lecture|traduction-regles|redacteur|questionneur|calendrier)", "methodes/lecture-des-questions"),
    (r"(calibration|platt|taille-mises|reflexion|agregation|plafon|baisse-temps|gjp|jackisch|alarme)", "methodes/calibration-et-agregation"),
    (r"(b-|a-plus-b|classe|taux-base|motifs|aiguillage|regimes|jugement-semblables|jugement-doublons|jugement-sens|comptes-cumules)", "methodes/taux-de-base"),
    (r"(jugement|cartes|alphabet|m-officiel|figures|combinaisons|sans-matrice|ombre-absence|apprentissage-liens|psychometrie|accord-lecteur|couverture-alphabet|position-ecosysteme|structure-arbre|dossier-interne|garde-fou|choix-multiple|candidat)", "methodes/jugement-et-alphabet"),
    (r"(tendance|attention|sursauts|wikipedia|emotions|silence|signaux|langage|desaccord|credibilite|indicateurs|telegram|conseil|contexte|proxemie|couche-ecosysteme|sondes|briefs|verification-relations|reseau|graphe|reciprocite)", "methodes/signaux-et-ecosysteme"),
    (r"(seuils-de-prix|fourchettes|gpr|series|seuil-statistique|inflation|resultats-entreprises|kalman|indicateurs-lents|banque-centrale|couverture-numerique)", "domaine/marches-et-statistiques"),
    (r"(accords|acteurs-de-veto|conflit|conflictforecast|front|geo-math|escalade|richardson|alerte|maintien|contagion)", "domaine/conflits-et-accords"),
    (r"(scrutin|etalon|election)", "domaine/elections"),
    (r"(tennis|football|elo|competitions)", "domaine/sport-et-competitions"),
    (r"(rencontres|sommets|justice|annonces|produits|decision-institution|taux-execution)", "domaine/institutions-et-decisions"),
    (r"(modeles-ia|meilleur-modele|seuil-test)", "domaine/technologie-et-ia"),
    (r"(rougeole|epidemie)", "domaine/sante"),
    (r"(meteo|agro|seuils-agro)", "domaine/climat-et-agriculture"),
]


def branche(nom: str) -> str:
    for motif, b in BRANCHES:
        if re.search(motif, nom):
            return b
    return "methodes/autres"


def _statut_essai(e: dict) -> tuple[str, str]:
    v = str(e.get("verdict") or "")
    if e.get("statut") == "ouvert":
        return "en_test", e.get("objet", "")[:160]
    if re.match(r"(?i)\s*(adopt(?!ion suspendue)|crit[èe]re atteint)", v):   # verdict qui commence par l'adoption
        return "validee_test", v[:200]
    if re.search(r"(?i)clos sans verdict|caduc|suspendu|sommeil", v):
        return "sans_verdict", v[:200]
    if re.search(r"(?i)non adopt|non retenu|non reproduit|non tranch|non atteint|pire", v):
        return "rejetee", v[:200]
    if re.search(r"(?i)adopt|critère atteint|retenu", v):
        return "validee_test", v[:200]
    return "sans_verdict", v[:200]


def construire(dossier: Path = Path("preenregistrements")) -> dict:
    import essais
    par_doc: dict[str, list] = {}
    for nom, e in essais.ESSAIS.items():
        par_doc.setdefault(Path(e["doc"]).stem, []).append((nom, e))
    out = []
    for f in sorted(dossier.glob("*.md")):
        n = f.stem
        if n == "README":
            continue
        t = f.read_text(encoding="utf-8")
        titre = re.sub(r"\s*\((préenregistrement|pré-enregistrement|procédure)[^)]*\)\s*$", "", (re.search(r"^# (.+)$", t, re.M) or [None, n])[1], flags=re.I)
        titre = re.sub(r"^(Préenregistrement|Pré-enregistrement)\s*[:—-]\s*", "", titre).strip()[:160]
        date = (re.search(r"20\d\d-\d\d-\d\d", t) or [None])[0]
        essais_lies = par_doc.get(n, [])
        if essais_lies:
            statuts = [_statut_essai(e) for _, e in essais_lies]
            ordre = ["validee_test", "en_test", "rejetee", "sans_verdict"]
            statut, detail = sorted(statuts, key=lambda s: ordre.index(s[0]))[0]
            source, a_verifier = "essais.py (registre des essais)", False
        else:
            s, detail = STATUTS.get(n, (None, ""))
            statut, a_verifier = (s, False) if s else ("non_verifiee", True)
            source = "verdict du préenregistrement ou décision de l'auteur" if s else "aucun verdict trouvé"
        out.append({"id": n, "titre": titre, "date": date, "branche": branche(n), "statut": statut,
                    "libelle": LIBELLES[statut], "detail": detail, "en_service": n in EN_SERVICE,
                    "essais": [k for k, _ in essais_lies], "doc": f"preenregistrements/{f.name}", "source": source,
                    "a_verifier": a_verifier})
    compte = Counter(h["statut"] for h in out)
    return {"genere_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "note": "Inventaire automatique, à valider par l'auteur. « validée sur Metaculus » reste vide tant qu'aucun "
                    "effet n'est établi sur les prévisions postées (environ 50 questions résolues : trop peu).",
            "comptes": {LIBELLES[k]: v for k, v in compte.items()}, "en_service": sum(h["en_service"] for h in out),
            "a_verifier": sum(h["a_verifier"] for h in out), "hypotheses": out}


if __name__ == "__main__":
    d = construire()
    SORTIE.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: d[k] for k in ("comptes", "en_service", "a_verifier")}, ensure_ascii=False))
    sys.exit(0)
