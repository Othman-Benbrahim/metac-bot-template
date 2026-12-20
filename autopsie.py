"""Autopsie de chaque prévision résolue (2026-12-06, 16 h 59, accord de l'auteur).

Après la résolution d'une question, on mesure ce qui a joué et le modèle commente son résultat. Garde-fous, fixés
avant tout résultat :
- JUGER LE RAISONNEMENT, PAS L'ISSUE (biais du résultat connu) : le modèle reçoit ce que le bot avait au moment de
  prévoir (la justification postée, datée), plus l'issue ; une bonne prévision malchanceuse doit être classée
  « malchance », pas condamnée.
- CAUSE classée parmi : information_manquante (le fait décisif était trouvable mais absent de la justification),
  mauvaise_lecture (le fait était là mais sous-pesé), question_mal_comprise (critères ou échéance mal lus), malchance
  (prévision raisonnable, issue improbable), bonne_prevision (le bot avait raison). « Inconnu » est admis.
- SCORE contre une référence : la part de « oui » des questions semblables, quand la justification la donne
  (« Starting point »), sinon 50 %.
- Ce qui s'est passé : une recherche Keenable après la résolution, titres et liens seulement (jamais le texte).
- UNE QUESTION ISOLÉE EST DU BRUIT : les pistes s'accumulent ; registre/autopsies-bilan.json compte les causes et
  les pistes qui reviennent. On ne teste (préenregistré, ForecastBench pour tout changement algorithmique) que ce qui
  revient sur plusieurs questions, jamais à partir d'un seul cas.
Questions binaires seulement pour l'instant. Modèles : decouverte_ia (Azure, puis OVH, puis Gemini selon les clés).
Sortie publique (registre/autopsies.jsonl), affichée sur la page Metaculus du site de la carte.
    uv run python autopsie.py [--max 10]
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

REGISTRE = Path("registre")
SORTIE = REGISTRE / "autopsies.jsonl"
BILAN = REGISTRE / "autopsies-bilan.json"
# 2026-12-12 (demande de l'auteur, 17 h 25 : « malchance » ne doit pas cacher un mécanisme qui a lâché) : deux causes de
# dysfonctionnement en plus ; « malchance » n'est admise que si aucune des deux ne s'applique, et le CODE la refuse
# quand les faits datés la contredisent (voir corriger_cause).
CAUSES = ("information_manquante", "mauvaise_lecture", "question_mal_comprise", "pas_de_mise_a_jour",
          "decision_programmee_negligee", "malchance", "bonne_prevision", "sous_la_reference", "inconnu")
DYSFONCTIONNEMENTS = ("information_manquante", "mauvaise_lecture", "question_mal_comprise", "pas_de_mise_a_jour",
                      "decision_programmee_negligee")
TYPES_PISTE = ("recherche", "lecture", "calibration", "question", "autre")
MAX_PAR_PASSAGE = 10

REGLES = ("Tu fais l'autopsie d'une prévision de probabilité déjà résolue. Juge le RAISONNEMENT au moment où il a été "
          "fait, pas l'issue : une prévision raisonnable peut perdre par malchance, et c'est une conclusion valable. "
          "Sépare ce que le bot pouvait savoir à sa date de prévision de ce qui n'est arrivé qu'ensuite. "
          # 2026-12-20 (relevés de la carte, décision de l'auteur) : les questions du tournoi se ferment aux prévisions
          # peu après leur ouverture ; « revoir la prévision avant l'échéance » n'est pas un remède possible
          "Les questions du tournoi se ferment aux prévisions peu après leur ouverture : le bot ne peut pas revoir sa "
          "prévision ensuite. Tes pistes portent donc sur la PREMIÈRE prévision (ce qu'il fallait chercher, lire ou "
          "anticiper à cette date), jamais sur une mise à jour, une veille ou une surveillance après coup. Sois bref et "
          "concret, en français. Réponds uniquement par un objet JSON.")


def _jsonl(f: Path) -> list[dict]:
    try:
        return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, ValueError):
        return []


def _essai(x: dict) -> bool:
    return x.get("mode") == "test_questions" or str(x.get("publie")).lower() == "false"


def borne(p: float) -> float:
    return min(max(float(p), 0.001), 0.999)


def reference(commentaire: str) -> float | None:
    """Taux de base annoncé par la justification postée (« Starting point: share of YES … : 0.129 »)."""
    m = re.search(r"Starting point[^:]*:[^0-9]*([01](?:\.\d+)?)", commentaire or "")
    try:
        v = float(m.group(1)) if m else None
    except ValueError:
        return None
    return v if v is not None and 0 <= v <= 1 else None


def scores(p: float, y: int, ref: float | None) -> dict:
    p, r = borne(p), borne(ref if ref is not None else 0.5)
    lp = math.log(p if y else 1 - p)
    lr = math.log(r if y else 1 - r)
    return {"brier": round((p - y) ** 2, 4), "score_reference": round(100 * (math.log2(p if y else 1 - p) + 1), 1),
            "reference": round(r, 3), "reference_origine": "taux de base annoncé" if ref is not None else "50 %",
            "gain_sur_reference": round(100 * (lp - lr), 1)}   # points de score de pair : > 0, mieux que la référence


def a_autopsier(registre: Path = REGISTRE, refaire: set[str] | None = None) -> list[dict]:
    """Dernière prévision publiée de chaque question binaire résolue, sans autopsie (ou dont l'autopsie est à refaire)."""
    import valeur_postee as vp
    issues = {str(x["question_id"]): int(x["issue"]) for x in _jsonl(registre / "issues.jsonl") if "issue" in x}
    finales = vp.finales(registre)
    journal = _jsonl(registre / "journal-bot.jsonl")
    cles = vp.cles_registre(registre)
    derniere: dict[str, dict] = {}
    for x in journal:
        q = str(x.get("question_id"))
        if _essai(x) or q not in issues or x.get("p_poste") in (None, ""):
            continue
        # 2026-12-17 (corrections-score-2026-12-17.md, A2) : la probabilité RÉELLEMENT postée (après juge et briques),
        # pas celle de journal-bot, écrite avant ; celle du journal reste à côté pour mémoire.
        derniere[q] = {**x, "p_poste_journal": x["p_poste"], "p_poste": vp.p_finale(x, finales, cles), "issue": issues[q],
                       "previsions": derniere.get(q, {}).get("previsions", 0) + 1}
    # une autopsie faite sur une autre probabilité que celle réellement postée est refaite
    faites = {str(x["question_id"]) for x in _jsonl(registre / "autopsies.jsonl")
              if str(x["question_id"]) not in derniere or x.get("p_poste") is None
              or abs(float(x["p_poste"]) - float(derniere[str(x["question_id"])]["p_poste"])) <= 0.005}
    faites -= (refaire or set())
    derniere = {q: x for q, x in derniere.items() if q not in faites}
    return sorted(derniere.values(), key=lambda x: str(x.get("resolution_prevue") or ""))


def apres_coup(titre: str, jour: str, chercher=None) -> list[dict]:
    """Titres et liens publiés jusqu'à aujourd'hui sur la question (ce qui s'est passé) ; jamais le texte."""
    import keenable
    chercher = chercher or keenable.chercher
    try:
        r = chercher(titre, jour)
    except Exception:
        return []
    return [{"titre": x.get("titre", "")[:200], "url": x.get("url", ""), "domaine": x.get("domaine", ""),
             "date": (x.get("date") or x.get("publie") or "")[:10]} for x in (r.get("resultats") or [])[:6]]


def decisions_programmees(x: dict) -> list[str]:
    """Décisions du calendrier (moments.py, règle préenregistrée au_registre) datées entre la prévision et l'échéance."""
    try:
        import moments
        from datetime import date as _d
        d0 = _d.fromisoformat(str(x.get("date_information"))[:10])
        d1 = _d.fromisoformat(str(x.get("resolution_prevue"))[:10])
        M = [m for m in moments.construire(d0 - timedelta(days=1), d1 + timedelta(days=1))]
        q = {"jeu": d0.isoformat(), "resolue_le": d1.isoformat(), "titre": x.get("titre") or ""}
        return sorted({f"{m['date']} {m.get('evenement', '')}" for m in moments.au_registre(q, moments._index(M))})[:5]
    except Exception:
        return []


def corriger_cause(a: dict, x: dict, decisions: list[str]) -> dict:
    """Le code refuse « malchance » et « bonne_prevision » quand la prévision était du mauvais côté et que les faits
    datés montrent un mécanisme qui a lâché (2026-12-12 : la Fed était passée en « bonne_prevision » à 28 % sur un oui) :
    - une décision du calendrier tombait dans la période → decision_programmee_negligee ;
    - le fait décisif est daté après la prévision et avant l'échéance, et aucune prévision n'a suivi → pas_de_mise_a_jour.
    « malchance » est aussi refusée du bon côté si le fait décisif tombe dans la période (rien n'a été revu).
    La cause donnée par le modèle est gardée (cause_modele)."""
    c = a.get("cause")
    if c not in ("malchance", "bonne_prevision"):
        return a
    d = str(a.get("date_fait_decisif") or "")[:10]
    d0, d1 = str(x.get("date_information") or "")[:10], str(x.get("resolution_prevue") or "")[:10]
    mauvais_cote = (float(x["p_poste"]) >= 0.5) != bool(x["issue"])
    fait_dans_periode = bool(re.match(r"\d{4}-\d{2}-\d{2}$", d)) and d0 < d <= d1
    if mauvais_cote and decisions:
        return {**a, "cause": "decision_programmee_negligee", "cause_modele": c}
    if fait_dans_periode and (mauvais_cote or c == "malchance") and int(x.get("previsions") or 1) <= 1:
        return {**a, "cause": "pas_de_mise_a_jour", "cause_modele": c}
    return a


def cause_coherente(ligne: dict) -> dict:
    """2026-12-20 (relevés de la carte, décision de l'auteur) : « bonne_prevision » est refusée quand la prévision fait
    moins bien que la référence (gain négatif) : elle devient « sous_la_reference » (du bon côté, mais le taux de base
    faisait mieux) ; la cause du modèle est gardée (cause_modele)."""
    try:
        g = float(ligne.get("gain_sur_reference"))
    except (TypeError, ValueError):
        return ligne
    if ligne.get("cause") != "bonne_prevision":
        return ligne
    try:
        bon_cote = (float(ligne.get("p_poste")) >= 0.5) == bool(int(ligne.get("issue")))
    except (TypeError, ValueError):
        bon_cote = True
    if not bon_cote:                              # « bonne prévision » du mauvais côté : cause illisible
        return {**ligne, "cause": "inconnu", "cause_modele": ligne.get("cause_modele") or "bonne_prevision"}
    if g < 0:
        return {**ligne, "cause": "sous_la_reference", "cause_modele": ligne.get("cause_modele") or "bonne_prevision"}
    return ligne


def dernieres(lignes: list[dict]) -> list[dict]:
    """Une seule autopsie par question : la plus récente (une autopsie refaite remplace l'ancienne), cause cohérente."""
    garde: dict[str, dict] = {}
    for x in sorted(lignes, key=lambda x: str(x.get("autopsie_le") or "")):
        garde[str(x.get("question_id"))] = cause_coherente(x)
    return list(garde.values())


def demander_autopsie(x: dict, sc: dict, faits: list[dict], compteur, appel=None, decisions: list[str] | None = None) -> dict:
    import decouverte_ia as dia
    lignes_faits = "\n".join(f"- {f['date']} {f['domaine']} : {f['titre']}" for f in faits) or "- (aucun titre trouvé)"
    decisions = decisions or []
    texte = (f"Question : {x.get('titre', '')}\n"
             f"Date de la prévision : {x.get('date_information')} ; échéance : {x.get('resolution_prevue')}\n"
             f"Probabilité postée : {float(x['p_poste']):.0%} ; issue : {'OUI' if x['issue'] else 'NON'}\n"
             f"Référence (taux de base) : {sc['reference']:.0%} ({sc['reference_origine']}) ; "
             f"gain sur la référence : {sc['gain_sur_reference']:+.1f} points\n\n"
             f"Justification postée par le bot à sa date (tronquée) :\n{str(x.get('commentaire') or '')[:4000]}\n\n"
             f"Titres publiés depuis (ce qui s'est passé, peut contenir des faits postérieurs à la prévision) :\n"
             f"{lignes_faits}\n\n"
             f"Décisions programmées (calendrier) entre la prévision et l'échéance : "
             f"{'; '.join(decisions) if decisions else 'aucune trouvée'}\n"
             f"Nombre de prévisions publiées sur cette question : {x.get('previsions', 1)}\n\n"
             "Classe la cause principale du résultat : " + " | ".join(CAUSES) + ". "
             "information_manquante = le fait décisif était trouvable à la date de prévision mais absent de la "
             "justification ; mauvaise_lecture = il y était mais a été sous-pesé ; question_mal_comprise = critères ou "
             "échéance mal lus ; pas_de_mise_a_jour = le fait décisif est apparu après la prévision mais avant "
             "l'échéance (la question étant fermée aux prévisions, ce n'est pas une faute de mise à jour : la seule piste "
             "est de mieux anticiper ce fait à la première prévision) ; decision_programmee_negligee = la question se jouait à "
             "une décision datée d'avance (calendrier) et la prévision ne l'a pas prise en compte ; malchance = SEULEMENT "
             "si aucun mécanisme du bot n'a lâché (prévision raisonnable, rien de trouvable ni de programmé, issue "
             "improbable) ; bonne_prevision = le bot avait "
             "raison (prévision du côté de l'issue) et pour de bonnes raisons, et a fait mieux que la référence ; jamais "
             "pour une prévision du mauvais côté ; sous_la_reference = du bon côté, mais moins bien que la référence "
             "(le taux de base faisait mieux). Puis au plus 3 pistes d'amélioration (sur la première prévision, pas de "
             "mise à jour possible), chacune d'un type parmi "
             + " | ".join(TYPES_PISTE) + ". "
             'Format : {"cause": "…", "explication": "2 phrases au plus", "fait_decisif": "une phrase ou vide", '
             '"date_fait_decisif": "AAAA-MM-JJ ou vide", '
             '"fait_dans_la_justification": "oui|non|inconnu", "qualite_raisonnement": "bonne|moyenne|faible", '
             '"pistes": [{"type": "recherche", "piste": "une phrase"}]}')
    d = dia.demander([{"role": "system", "content": REGLES}, {"role": "user", "content": texte}], compteur, appel) or {}
    cause = d.get("cause") if d.get("cause") in CAUSES else "inconnu"
    pistes = [{"type": p.get("type") if p.get("type") in TYPES_PISTE else "autre", "piste": str(p.get("piste") or "")[:300]}
              for p in (d.get("pistes") or []) if isinstance(p, dict) and p.get("piste")][:3]
    return {"cause": cause, "explication": str(d.get("explication") or "")[:500],
            "fait_decisif": str(d.get("fait_decisif") or "")[:300],
            "date_fait_decisif": str(d.get("date_fait_decisif") or "")[:10],
            "fait_dans_la_justification": d.get("fait_dans_la_justification") if d.get("fait_dans_la_justification")
            in ("oui", "non", "inconnu") else "inconnu",
            "qualite_raisonnement": d.get("qualite_raisonnement") if d.get("qualite_raisonnement")
            in ("bonne", "moyenne", "faible") else "inconnue",
            "pistes": pistes, "repondu": bool(d)}


def bilan(lignes: list[dict]) -> dict:
    """Ce qui revient : causes, types de pistes, et le score selon la cause (descriptif, pas un test)."""
    lignes = dernieres(lignes)                         # dernière autopsie de chaque question, cause cohérente
    causes = Counter(x["cause"] for x in lignes)
    types = Counter(p["type"] for x in lignes for p in x.get("pistes") or [])
    par_cause = {c: {"n": n, "gain_moyen": round(sum(x["gain_sur_reference"] for x in lignes if x["cause"] == c) / n, 1)}
                 for c, n in causes.items()}
    return {"calcule_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "autopsies": len(lignes),
            "causes": par_cause, "types_de_pistes": dict(types),
            "lecture": "Descriptif. Une piste n'est testée (préenregistrée) que si elle revient sur plusieurs questions ; "
                       "« malchance » et « bonne_prevision » ne demandent aucun changement ; « malchance » n'est "
                       "admise que si aucun mécanisme n'a lâché (contrôlé par le code depuis le 2026-12-12)."}


def principal(maxi: int = MAX_PAR_PASSAGE, registre: Path = REGISTRE, appel=None, chercher=None,
              refaire: set[str] | None = None) -> dict:
    import decouverte_ia as dia
    compteur = dia.Compteur()
    if not dia.ordre_modeles():
        return {"erreur": "aucun modèle disponible (clés)"}
    jour = (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()
    faites = []
    for x in a_autopsier(registre, refaire)[:maxi]:
        sc = scores(float(x["p_poste"]), x["issue"], reference(x.get("commentaire") or ""))
        faits = apres_coup(x.get("titre") or "", jour, chercher)
        decisions = decisions_programmees(x)
        a = demander_autopsie(x, sc, faits, compteur, appel, decisions)
        if not a.pop("repondu"):
            continue                                  # aucune IA n'a répondu : on réessaiera au passage suivant
        a = corriger_cause(a, x, decisions)
        a = cause_coherente({**a, "gain_sur_reference": sc["gain_sur_reference"], "p_poste": x["p_poste"],
                             "issue": x["issue"]})
        a["decisions_programmees"] = decisions
        ligne = {"question_id": str(x["question_id"]), "titre": (x.get("titre") or "")[:300], "url": x.get("url"),
                 "date_prevision": x.get("date_information"), "echeance": x.get("resolution_prevue"),
                 "p_poste": round(float(x["p_poste"]), 4), "bras_poste": x.get("bras_poste"), "issue": x["issue"],
                 "previsions_publiees": x["previsions"], **sc, **a,
                 "apres_coup": [{"titre": f["titre"], "url": f["url"]} for f in faits[:4]],
                 "autopsie_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
        with open(registre / "autopsies.jsonl", "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(ligne, ensure_ascii=False, sort_keys=True) + "\n")
        faites.append(ligne)
    toutes = _jsonl(registre / "autopsies.jsonl")
    # 2026-12-20 : causes incohérentes déjà écrites corrigées sur place (cause du modèle gardée) ; idempotent
    corrigees = [cause_coherente(x) for x in toutes]
    if corrigees != toutes:
        (registre / "autopsies.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n"
                                                          for x in corrigees), encoding="utf-8")
        toutes = corrigees
    (registre / "autopsies-bilan.json").write_text(json.dumps(bilan(toutes), ensure_ascii=False, indent=1) + "\n",
                                                   encoding="utf-8")
    return {"nouvelles_autopsies": len(faites), "total": len(toutes), "appels_ia": compteur.appels,
            "jetons_entree": compteur.entree, "jetons_sortie": compteur.sortie, "modeles": dict(compteur.modeles)}


if __name__ == "__main__":
    m = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else MAX_PAR_PASSAGE
    r = set(sys.argv[sys.argv.index("--refaire") + 1].split(",")) if "--refaire" in sys.argv else None
    print(json.dumps(principal(m, refaire=r), ensure_ascii=False))
