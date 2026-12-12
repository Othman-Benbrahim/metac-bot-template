"""Bras M du bot : l'alphabet en matriochka, posté sur les questions binaires de jugement (bot 0.10.253).

Décision d'auteur du 2026-11-18, 5 h 55 (« Oui, je valide »), après le banc des questions de jugement Metaculus
(claude/resultat-jugement-alphabet-2026-11-18.md) : sur 309 questions, M 0,362 contre A 0,381 et la foule 0,384, sans
atteindre le critère préenregistré (intervalle corrigé [−0,075 ; +0,031]). Adoption assumée par l'auteur : le pari est
favorable et le pire cas plausible est petit. Contrepartie : A reste calculé et scellé à côté (il l'est déjà, avant
toute carte), et une RÈGLE D'ARRÊT fixée d'avance (preenregistrements/m-officiel.md) : après 100 questions résolues où
M a été posté, si la perte log moyenne de M dépasse celle de A de plus de 0,03, on revient en arrière.

Ce que fait le bras M, exactement comme dans le banc (mêmes consignes, banc_jugement_alphabet) :
  1. un taux de départ : les questions semblables déjà résolues (TF-IDF sur le registre ForecastBench,
     registre/jugement-questions.jsonl, résolues avant aujourd'hui) ;
  2. sept notes séparées de 1 à 4, une par carte, sans probabilité ;
  3. le jugement final, qui voit le taux de départ, les notes et la recherche du bot.
Différences avec le banc, dites ici : le modèle est le modèle principal du bot (gpt-5-mini dans le banc) et la recherche
est celle du bot. Le bras M n'est pas posté quand B vient d'un compte calculé ou d'une vue fixée par un banc (les
taux calculés ont leurs propres essais) ; il ne remplace que A, et B tiré de la seule vue du modèle.
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from functools import lru_cache

import alphabet_pipeline as ap
import banc_jugement as bj
import banc_jugement_alphabet as bja

POSTER_M = True
METHODES_GARDEES = ("compte_", "fixee")      # B calculé : M ne le remplace pas
SEUIL_ARRET, N_ARRET = 0.03, 100
DEPART_MOMENT = True   # 2026-12-12 : essai préenregistré gagné (preenregistrements/depart-moment.md,
                       # registre/banc-depart-moment.json : δ −0,128, IC [−0,263 ; −0,004]) : quand une décision du
                       # calendrier tombe dans la période, le point de départ est l'avis du modèle seul, pas les semblables
FENETRE_MAX_JOURS = 262   # plus longue période (jeu → résolution) des questions mesurées par l'essai : au-delà, la règle
                          # sortirait de la population testée (relecture indépendante du 2026-12-12)
FAMILLES_EN = {"Banque centrale": "central bank", "Élection": "election", "Statistique publiée": "official statistics",
               "Sommet, rencontre": "summit or EU Council"}
OMBRE_C = False   # 0.10.265 : ombre du point de départ C, ÉTEINTE tant que l'essai à blanc sur les questions ouvertes
                  # (mise_au_point/ombre_c_ouvertes.py) n'a pas été relu et validé par l'auteur


@lru_cache(maxsize=1)
def _historique() -> tuple[dict, ...]:
    if not bj.REGISTRE.exists():
        return ()
    xs = [json.loads(l) for l in bj.REGISTRE.read_text(encoding="utf-8").splitlines() if l.strip()]
    return tuple(xs)


def semblables(titre: str, cloture: date, aujourdhui: date) -> float | None:
    """Taux de OUI des questions semblables résolues avant aujourd'hui (même calcul que p_S du banc)."""
    # cohorte complète (clôture passée depuis 30 jours) : la même parade au biais de censure que le banc
    hist = bj.cohorte_complete([dict(x) for x in _historique()], aujourdhui)
    if not hist:
        return None
    vive = {"source": "metaculus", "id": "__vive__", "jeu": aujourdhui.isoformat(), "titre": titre,
            "horizon": max(0, (cloture - aujourdhui).days), "resolue_le": "9999-12-31", "cloture": "9999-12-31",
            "issue": 0}
    xs = hist + [vive]
    bj.calculer(xs)
    return float(xs[-1]["p_S"])


@lru_cache(maxsize=1)
def _catalogue() -> dict:
    import couverture_regles as cr
    return cr.catalogue()


def ombre_c(titre: str, cloture: date, aujourdhui: date, p_depart: float) -> dict | None:
    """0.10.265 (décision d'auteur du 2026-11-21, 16 h 17, après l'essai adopté preenregistrements/traduction-regles.md) :
    EN OMBRE, le point de départ C = combinaison du taux des semblables et des règles traduites par le code (carte robot,
    traduction_regles ; sondages collectés à la volée par les mêmes règles que le banc). Rien de posté ; tout est gardé
    dans la ligne du registre (bras_M.ombre_C) pour l'audit et le score."""
    import carte_robot
    import collecte_sondages as cs
    import traduction_regles as tr
    regles = carte_robot.rattacher(titre, _catalogue())
    if not regles:
        return None
    jeu, h = aujourdhui.isoformat(), max(0, (cloture - aujourdhui).days)
    sond = cs.pour_question(titre, jeu) if set(regles) & cs.REGLES_SONDAGES else None
    ps = {}
    for r in regles:
        try:
            p = tr.p_regle(r, titre, h, jeu, cloture.isoformat(), "", sond)
        except Exception:
            p = None
        if p is not None:
            ps[r] = round(p, 4)
    out = {"regles_rattachees": regles, "regles_traduites": ps,
           "p_C": round(tr.combiner(p_depart, list(ps.values())), 4) if ps else None}
    if sond is not None:
        out["sondages"] = {k: sond.get(k) for k in ("statut", "source", "page", "sujet", "colonne_sujet", "moyennes",
                                                     "alertes", "controle_wikipedia", "essais") if sond.get(k) is not None}
    return out


def decisions_programmees(titre: str, cloture: date, aujourdhui: date) -> list[dict]:
    """Décisions du calendrier datées entre aujourd'hui et la clôture, par la règle exacte de l'essai
    (moments.au_registre ; types avec historique, origine calendrier, comme banc_depart_moment.candidates).
    Rien au-delà de FENETRE_MAX_JOURS (population de l'essai)."""
    import moments
    if (cloture - aujourdhui).days > FENETRE_MAX_JOURS:
        return []
    M = [m for m in moments.construire(aujourdhui - timedelta(days=1), cloture + timedelta(days=1))
         if m["_type"] in moments.AVEC_HISTORIQUE and m["origine"].startswith("calendrier (")]
    q = {"jeu": aujourdhui.isoformat(), "resolue_le": cloture.isoformat(), "titre": titre}
    vus = {(m["date"], m.get("evenement", ""), m.get("famille", "")) for m in moments.au_registre(q, moments._index(M))}
    return [{"date": d, "evenement": e, "famille": f} for d, e, f in sorted(vus)][:5]


def familles_en(decisions: list[dict]) -> str:
    return ", ".join(sorted({FAMILLES_EN.get(d.get("famille", ""), "scheduled event") for d in decisions}))


async def prevoir_m(llm: ap.Llm, titre: str, criteres: str, contexte: str, cloture: date, recherche: str,
                    aujourdhui: date) -> dict:
    """Rend {"statut", "p_depart", "notes", "p", "raison"} ; statut « erreur » avec motif si une étape échoue."""
    try:
        p_b = semblables(titre, cloture, aujourdhui)
    except Exception as e:
        return {"statut": "erreur", "motif": f"semblables : {type(e).__name__}: {e}"[:300]}
    if p_b is None:
        return {"statut": "erreur", "motif": "registre des questions semblables absent"}
    try:
        oc = ombre_c(titre, cloture, aujourdhui, p_b) if OMBRE_C else None
    except Exception as e:                                     # l'ombre qui échoue ne bloque rien
        oc = {"erreur": f"{type(e).__name__}: {e}"[:300]}
    decisions, erreur_cal = [], None
    if DEPART_MOMENT:
        try:
            decisions = decisions_programmees(titre, cloture, aujourdhui)
        except Exception as e:                                 # le calendrier qui échoue : départ habituel
            decisions, erreur_cal = [], f"{type(e).__name__}: {e}"[:200]
    if decisions:
        r_m = await _prevoir_m_moment(llm, titre, criteres, contexte, cloture, recherche, aujourdhui, p_b, decisions)
    else:
        r_m = await _prevoir_m(llm, titre, criteres, contexte, cloture, recherche, aujourdhui, p_b)
    if erreur_cal:
        r_m["depart_erreur"] = erreur_cal
    if oc is not None:
        r_m["ombre_C"] = oc
    return r_m


async def _prevoir_m(llm: ap.Llm, titre: str, criteres: str, contexte: str, cloture: date, recherche: str,
                     aujourdhui: date, p_b: float) -> dict:
    if recherche_vide(recherche) and abstention_active():
        # pas de recherche : le modèle ne juge pas à l'aveugle ; on poste le taux des questions semblables
        return {"statut": "estime", "abstention": True, "p_depart": round(p_b, 4), "notes": {},
                "p": round(min(0.99, max(0.01, p_b)), 4), "raison": "no usable research: similar-questions rate posted"}
    q = {"titre": titre, "criteres": criteres or "", "contexte": contexte or "", "cloture": cloture.isoformat()}
    jeu = aujourdhui.isoformat()
    try:
        notes = bja.lire_notes(ap.extraire_json(await llm(bja.consigne_notes(q, p_b, recherche, jeu))))
        if len(notes) < 4:
            return {"statut": "erreur", "p_depart": round(p_b, 4), "motif": f"notes illisibles ({len(notes)} sur 7)"}
        r = ap.extraire_json(await llm(bja.consigne_finale(q, p_b, notes, recherche, jeu)))
        p = float(r["p"])
    except Exception as e:
        return {"statut": "erreur", "p_depart": round(p_b, 4), "motif": f"{type(e).__name__}: {e}"[:300]}
    if not 0 < p < 1:
        return {"statut": "erreur", "p_depart": round(p_b, 4), "notes": notes, "motif": f"probabilité hors bornes : {p}"}
    return {"statut": "estime", "p_depart": round(p_b, 4), "notes": notes, "p": round(min(0.99, max(0.01, p)), 4),
            "raison": str(r.get("raison", ""))[:500]}


async def _prevoir_m_moment(llm: ap.Llm, titre: str, criteres: str, contexte: str, cloture: date, recherche: str,
                            aujourdhui: date, p_b: float, decisions: list[str]) -> dict:
    """Version 2 de l'essai depart-moment, mêmes consignes que le banc : avis du modèle seul (consigne du bras A sans le
    taux de base), puis notes et jugement final avec ce point de départ. p_semblables est gardé pour l'audit."""
    import banc_depart_moment as bdm
    if recherche_vide(recherche) and abstention_active():
        return await _prevoir_m(llm, titre, criteres, contexte, cloture, recherche, aujourdhui, p_b)
    q = {"titre": titre, "criteres": criteres or "", "contexte": contexte or "", "cloture": cloture.isoformat()}
    jeu = aujourdhui.isoformat()
    base = {"depart": "modele_seul", "decisions_programmees": decisions, "p_semblables": round(p_b, 4),
            "jours_fenetre": (cloture - aujourdhui).days}
    try:
        p0 = float(ap.extraire_json(await llm(bdm.consigne_seul(bja.consigne_a(q, p_b, recherche, jeu))))["p"])
        if p0 != p0:
            raise ValueError("avis seul illisible")
        p0 = min(0.99, max(0.01, p0))                          # comme le banc
        notes = bja.lire_notes(ap.extraire_json(await llm(bdm.vers_depart(bja.consigne_notes(q, p0, recherche, jeu)))))
        if len(notes) < 4:
            return {**base, "statut": "erreur", "p_depart": round(p0, 4), "motif": f"notes illisibles ({len(notes)} sur 7)"}
        r = ap.extraire_json(await llm(bdm.vers_depart(bja.consigne_finale(q, p0, notes, recherche, jeu))))
        p = float(r["p"])
    except Exception as e:
        return {**base, "statut": "erreur", "p_depart": None, "motif": f"{type(e).__name__}: {e}"[:300]}
    if not 0 < p < 1:
        return {**base, "statut": "erreur", "p_depart": round(p0, 4), "notes": notes, "motif": f"probabilité hors bornes : {p}"}
    return {**base, "statut": "estime", "p_depart": round(p0, 4), "notes": notes, "p": round(min(0.99, max(0.01, p)), 4),
            "raison": str(r.get("raison", ""))[:500]}


def m_coupe(env=None) -> bool:
    """0.10.263 : interrupteur manuel (variable du dépôt ALPHABET_POSTER_M = « non ») lu à chaque question."""
    import os
    env = os.environ if env is None else env
    return not POSTER_M or str(env.get("ALPHABET_POSTER_M", "")).strip().lower() in ("non", "0", "false", "off")


def recherche_vide(texte: str) -> bool:
    """0.10.263 : pas de quoi juger — rien, une panne, « aucun résultat », ou moins de 200 caractères utiles."""
    import alphabet_recherche as ar_
    import trace_recherche as tr
    # 2026-12-04 : l'ancienneté ajoutée aux dates (alphabet_recherche.dater) ne compte pas comme du contenu
    t = ar_.sans_foule(ar_.sans_anciennete((texte or "").strip()))[0].strip()
    t = t.split("\n", 1)[1].strip() if t.startswith("[moteur :") and "\n" in t else t
    return (len(t) < 200 or t.startswith("(recherche indisponible") or t == tr.AUCUN
            or "aucun moteur de recherche n'a répondu" in t)


def abstention_active(env=None) -> bool:
    """0.10.263 : règle « pas de recherche, pas de jugement du modèle », ÉTEINTE tant que le banc ne l'a pas jugée
    (preenregistrements/abstention.md) ; variable du dépôt ALPHABET_ABSTENTION = « oui » pour l'allumer."""
    import os
    env = os.environ if env is None else env
    return str(env.get("ALPHABET_ABSTENTION", "")).strip().lower() in ("oui", "1", "true", "on")


def choisir_m(poste: str, p_poste: float, methode_b: str | None, m: dict | None) -> tuple[str, float]:
    """M remplace A, ou B tiré de la seule vue du modèle ; jamais un taux calculé."""
    if m_coupe() or not m or m.get("statut") != "estime":
        return poste, p_poste
    if poste == "B" and str(methode_b or "").startswith(METHODES_GARDEES):
        return poste, p_poste
    if poste == "C":
        return poste, p_poste
    return "M", ap.borner(m["p"])


def texte_cartes(m: dict) -> str:
    """Les cartes dans le commentaire posté (en anglais, comme le reste du commentaire)."""
    noms = {"tendance": "GROWTH (recent trend)", "engagements": "RECIPROCITY (dated commitments)",
            "decideurs": "HIERARCHY (decision-makers)", "declencheur": "THRESHOLD (scheduled trigger)",
            "freins": "CONSTRAINT (obstacles; 4 = strong)", "duree": "PERIODICITY (time left vs. usual time)",
            "proportion": "PROPORTION (distance to resolution)"}
    lignes = ["Situational-alphabet cards, each scored separately from 1 to 4 before any probability "
              "(the scorer explains in French):"]
    for k, _, _ in bja.CRITERES:
        n = (m.get("notes") or {}).get(k)
        if n:
            lignes.append(f"- {noms[k]}: {n['note']}/4 — {n.get('pourquoi', '')}")
    return "\n".join(lignes)


def commentaire_m(p_A: float, m: dict, a_raison: str) -> str:
    if m.get("abstention"):
        return "\n".join([
            "Situational-alphabet bot. No usable research was found for this question, so no model judgment is "
            "posted (abstention rule, coded): the forecast is the share of YES among similar resolved questions, "
            f"{m['p_depart']:.3f}.", f"Arm A, model alone, NOT posted: {p_A:.3f}."])
    return "\n".join([
        "Situational-alphabet bot. Posted arm: M, the alphabet as nested simple situations (\"matriochka\").",
        (f"Starting point: model alone, because a scheduled calendar event "
         f"({familles_en(m.get('decisions_programmees') or [])}) falls in the question's period: {m['p_depart']:.3f} "
         f"(share of YES among similar resolved questions, not used: {m.get('p_semblables', 0):.3f}). This starting "
         f"point won a pre-registered test on 55 resolved non-Metaculus questions (2026-12-12)."
         if m.get("depart") == "modele_seul" else
         f"Starting point: share of YES among similar resolved questions: {m['p_depart']:.3f}."),
        texte_cartes(m),
        f"Final judgment from the starting point and the cards: {m['p']:.3f}. {m.get('raison', '')}",
        f"Arm A, model alone, sealed before the alphabet and NOT posted: {p_A:.3f}.",
        "Why M is posted: on 309 resolved Metaculus questions (pre-registered benchmark), M scored 0.362 in log loss "
        "against 0.381 for the model alone; the gain is not statistically established, so A is kept alongside and a "
        "pre-registered stop rule applies (author decision, 2026-11-18).",
        f"\nModel-alone reasoning:\n{a_raison}"])


def regle_arret(paires: list[tuple[float, float, int]]) -> dict:
    """paires (p_M, p_A, issue) des questions résolues où M a été posté."""
    pl = lambda p, y: -math.log(min(0.99, max(0.01, p)) if y else 1 - min(0.99, max(0.01, p)))
    n = len(paires)
    if not n:
        return {"n": 0, "verdict": f"en attente (0 sur {N_ARRET})"}
    ecart = sum(pl(m, y) - pl(a, y) for m, a, y in paires) / n
    out = {"n": n, "M": round(sum(pl(m, y) for m, _, y in paires) / n, 4),
           "A": round(sum(pl(a, y) for _, a, y in paires) / n, 4), "ecart_M_moins_A": round(ecart, 4)}
    if n < N_ARRET:
        out["verdict"] = f"en attente ({n} sur {N_ARRET})"
    else:
        out["verdict"] = ("ARRÊT : M derrière A de plus de 0,03 ; revenir en arrière (décision d'auteur à dater)"
                          if ecart > SEUIL_ARRET else "M maintenu")
    return out
