"""Apprentissage continu du classement en mode question (2026-12-06, demande de l'auteur 7 h 52 : « améliorer le
traitement des questions de façon continue »).

Protocole permanent, préenregistré une fois : preenregistrements/reclassement-question-continu.md. Chaque jour, sur le
serveur, si assez de notes « utile pour trancher » nouvelles sont arrivées :
1. on reprend toutes les notes du mode question (1 ou 0, la dernière l'emporte) qui portent leur « Pourquoi » ;
2. découpage dans le TEMPS : les questions notées en dernier (30 %) servent de test, les autres d'apprentissage ;
3. le CHALLENGER (régression logistique sur les 5 indices : objets, famille, sens, source, fraîcheur) est comparé au
   CHAMPION (poids en service) sur le test : AUC par question (au moins un oui et un non), écart apparié, bootstrap ;
4. le challenger remplace le champion seulement si la borne basse de l'intervalle à 90 % de l'écart est > 0, sur au
   moins MIN_TEST questions mesurables. Sinon rien ne change.
Chaque cycle laisse une ligne de CHIFFRES dans registre/apprentissage-question.jsonl (aucune question, aucun lien).
Les poids en service sont dans ~/alphabet/recherche/poids-question.json (privé), lus par recherche_question.py.
    uv run --with scikit-learn==1.5.2 python apprentissage_question.py
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import recherche_index as ri
import recherche_question as rq

JUGEMENTS = ri.INDEX.parent / "jugements.jsonl"
ETAT = ri.INDEX.parent / "apprentissage-question-etat.json"
SORTIE = Path("registre/apprentissage-question.jsonl")
INDICES = ["objets", "famille", "sens", "source", "fraicheur"]
NOUVELLES, MIN_TEST, PART_TEST, TIRAGES, GRAINE = 20, 10, 0.30, 5000, 20261206


def notes_question(jugements: Path) -> list[dict]:
    der: dict[tuple[str, str], dict] = {}
    for l in jugements.read_text(encoding="utf-8").splitlines() if jugements.exists() else []:
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if d.get("mode") != "question":
            continue
        k = (ri.norme(d.get("q") or ""), d.get("lien"))
        if d.get("note") in (0, 1):
            der[k] = d
        elif d.get("note") == -1:
            der.pop(k, None)
    out = []
    for (q, lien), d in der.items():
        r = d.get("raisons") or {}
        if all(isinstance(r.get(k), (int, float)) for k in INDICES):
            out.append({"q": q, "note": int(d["note"]), "date": d.get("date") or "", "x": [float(r[k]) for k in INDICES]})
    return out


def auc_par_question(lignes, scores) -> dict[str, float]:
    from sklearn.metrics import roc_auc_score
    g = defaultdict(list)
    for x, s in zip(lignes, scores):
        g[x["q"]].append((x["note"], s))
    return {q: float(roc_auc_score([a for a, _ in v], [b for _, b in v])) for q, v in g.items()
            if 0 < sum(a for a, _ in v) < len(v)}


def cycle(jugements: Path = JUGEMENTS, poids_fichier: Path = rq.POIDS_FICHIER, etat_fichier: Path = ETAT,
          forcer: bool = False) -> dict:
    from sklearn.linear_model import LogisticRegression
    lignes = notes_question(jugements)
    try:
        etat = json.loads(etat_fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        etat = {"notes_au_dernier_cycle": 0, "cycles": 0}
    r = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "notes": len(lignes),
         "preenregistrement": "preenregistrements/reclassement-question-continu.md"}
    if not forcer and len(lignes) - etat.get("notes_au_dernier_cycle", 0) < NOUVELLES:
        return {**r, "decision": f"attente : moins de {NOUVELLES} notes nouvelles depuis le dernier cycle"}
    premiere = {}
    for x in sorted(lignes, key=lambda x: x["date"]):
        premiere.setdefault(x["q"], x["date"])
    qs = sorted(premiere, key=lambda q: premiere[q])
    k = int(round(len(qs) * (1 - PART_TEST)))
    appr, test = set(qs[:k]), set(qs[k:])
    A = [x for x in lignes if x["q"] in appr]
    T = [x for x in lignes if x["q"] in test]
    champion = rq.poids_actuels(poids_fichier)
    r.update(questions={"apprentissage": len(appr), "test": len(test)}, champion=champion)
    ya = [x["note"] for x in A]
    if not A or len(set(ya)) < 2:
        etat.update(notes_au_dernier_cycle=len(lignes), cycles=etat.get("cycles", 0) + 1)
        etat_fichier.write_text(json.dumps(etat), encoding="utf-8")
        return {**r, "decision": "pas assez de oui et de non en apprentissage"}
    mod = LogisticRegression(C=1.0, max_iter=2000).fit(np.array([x["x"] for x in A]), ya)
    challenger = {k: round(float(w), 4) for k, w in zip(INDICES, mod.coef_[0])}
    sc = lambda p, x: sum(p[k] * v for k, v in zip(INDICES, x["x"]))          # noqa: E731
    a_ch = auc_par_question(T, [sc(challenger, x) for x in T])
    a_cp = auc_par_question(T, [sc(champion, x) for x in T])
    qm = sorted(set(a_ch) & set(a_cp))
    r.update(challenger=challenger, test_mesurables=len(qm))
    if len(qm) < MIN_TEST:
        decision = f"attente : {len(qm)} questions de test mesurables (il en faut {MIN_TEST})"
    else:
        d = np.array([a_ch[q] - a_cp[q] for q in qm])
        m = d[np.random.default_rng(GRAINE).integers(0, len(d), size=(TIRAGES, len(d)))].mean(axis=1)
        iv = [round(float(np.quantile(m, 0.05)), 4), round(float(np.quantile(m, 0.95)), 4)]
        r.update(auc_champion=round(float(np.mean([a_cp[q] for q in qm])), 4),
                 auc_challenger=round(float(np.mean([a_ch[q] for q in qm])), 4),
                 ecart=round(float(d.mean()), 4), intervalle_90=iv)
        if iv[0] > 0:
            poids_fichier.parent.mkdir(parents=True, exist_ok=True)
            poids_fichier.write_text(json.dumps({"poids": challenger, "date": r["date"], "ecart": r["ecart"],
                                                 "intervalle_90": iv}), encoding="utf-8")
            decision = "CHALLENGER RETENU : nouveaux poids en service"
        else:
            decision = "champion gardé : le challenger ne fait pas nettement mieux"
    etat.update(notes_au_dernier_cycle=len(lignes), cycles=etat.get("cycles", 0) + 1)
    etat_fichier.parent.mkdir(parents=True, exist_ok=True)
    etat_fichier.write_text(json.dumps(etat), encoding="utf-8")
    return {**r, "decision": decision}


def principal() -> int:
    r = cycle(forcer="--forcer" in sys.argv)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with SORTIE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
