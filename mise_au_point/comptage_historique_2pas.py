"""Banc du comptage par l'historique à 2 pas (préenregistrement preenregistrements/comptage-historique-2pas.md, validé
par l'auteur le 2026-12-17 à 22 h 49). Seule la cible change par rapport au banc comptage_historique.py : la valeur au
2ᵉ pas après la dernière valeur connue (le pas intermédiaire est sauté, comme une période en cours). Séries, dates,
fenêtre, lissage, bornes, plafond, rang aléatoire (même graine) et contrôles sont repris du premier banc, par import.
Passe unique ; écrit registre/comptage-historique-2pas.json.

    python mise_au_point/comptage_historique_2pas.py
"""
from __future__ import annotations

import json
import random
import sys
from bisect import bisect_right
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comptage_historique as b  # noqa: E402

SORTIE = b.REG / "comptage-historique-2pas.json"


def _plus(pas: str, j: str, n: int) -> str | None:
    for _ in range(n):
        j = b._suivant(pas, j)
    return j


def questions(s: dict, dates_quotidiennes: list[str]) -> list[tuple[list[float], float, str, str, list[str]]]:
    """(20 dernières valeurs, valeur au 2ᵉ pas, date de la question, date de la valeur jugée, fenêtre)."""
    V = s["valeurs"]
    cles = sorted(V)
    out = []
    if s["pas"] == "jour":
        for q in dates_quotidiennes:                       # mêmes règles que le premier banc, cible = dernier + 2 jours
            i = bisect_right(cles, (date.fromisoformat(q) - timedelta(days=1)).isoformat()) - 1
            if i < 0:
                continue
            dernier = cles[i]
            if (date.fromisoformat(q) - date.fromisoformat(dernier)).days != 1:
                continue
            if i + 1 < b.FENETRE:
                continue
            cible = _plus("jour", dernier, 2)
            if cible not in V:
                continue
            fen = cles[max(0, i + 1 - b.FENETRE):i + 1]
            out.append(([V[c] for c in fen], V[cible], q, cible, fen))
    else:
        for i in range(b.FENETRE, len(cles) - 1):          # mois ou semaine : cible = 2ᵉ relevé après la fenêtre
            precedent, sautee, cible = cles[i - 1], cles[i], cles[i + 1]
            if s["pas"] == "mois" and (b._suivant("mois", precedent) != sautee or b._suivant("mois", sautee) != cible):
                continue
            if s["pas"] == "semaine" and not all(
                    6 <= (date.fromisoformat(y) - date.fromisoformat(x)).days <= 8
                    for x, y in ((precedent, sautee), (sautee, cible))):
                continue
            fen = cles[max(0, i - b.FENETRE):i]
            if len(fen) < b.MINI:
                continue
            out.append(([V[c] for c in fen], V[cible], cible, cible, fen))
    return out


def principal() -> dict:
    S = b.series()
    fin = max(max(s["valeurs"]) for s in S.values() if s["pas"] == "jour")
    dates_q, d = [], b.DEBUT_QUOTIDIEN
    while d.isoformat() <= fin:
        dates_q.append(d.isoformat())
        d += timedelta(days=7)
    rng = random.Random(b.GRAINE)
    par_serie, ecartees, viol1, viol2 = {}, [], 0, 0
    set_q = set(dates_q)
    tous, par_famille = [], {}
    for nom in sorted(S):
        s = S[nom]
        Q = questions(s, dates_q)
        if len(Q) < b.MIN_QUESTIONS:
            ecartees.append({"serie": nom, "questions": len(Q)})
            continue
        us = []
        for passe, y, q, jy, fen in Q:
            if max(fen) >= jy or (s["pas"] == "jour" and (max(fen) >= q or jy < q)):   # contrôle 1
                viol1 += 1
                continue
            if s["pas"] == "jour" and q not in set_q:                                # contrôle 2
                viol2 += 1
                continue
            us.append(b.rang(passe, y, s["entier"], rng, s.get("plafond")))
        c80 = sum(0.1 <= u <= 0.9 for u in us) / len(us)
        c60 = sum(0.2 <= u <= 0.8 for u in us) / len(us)
        par_serie[nom] = {"famille": s["famille"], "questions": len(us), "couverture_80": round(c80, 4),
                          "couverture_60": round(c60, 4)}
        tous += us
        par_famille.setdefault(s["famille"], []).extend(us)
    c80 = sum(0.1 <= u <= 0.9 for u in tous) / max(1, len(tous))
    c60 = sum(0.2 <= u <= 0.8 for u in tous) / max(1, len(tous))
    familles = {f: {"questions": len(u), "couverture_80": round(sum(0.1 <= x <= 0.9 for x in u) / len(u), 4),
                    "couverture_60": round(sum(0.2 <= x <= 0.8 for x in u) / len(u), 4),
                    "series": sum(1 for v in par_serie.values() if v["famille"] == f)}
                for f, u in par_famille.items()}
    critere = 0.75 <= c80 <= 0.85 and 0.55 <= c60 <= 0.65
    valide = viol1 == 0 and viol2 == 0 and bool(tous)
    res = {"preenregistrement": "preenregistrements/comptage-historique-2pas.md",
           "controles": {"1_aucune_valeur_posterieure": {"violations": viol1, "passe": viol1 == 0},
                         "2_dates_communes_pas_quotidien": {"dates": len(dates_q), "premiere": dates_q[0],
                                                            "derniere": dates_q[-1], "violations": viol2,
                                                            "passe": viol2 == 0},
                         "3_series_ecartees_moins_de_100_questions": ecartees},
           "ensemble": {"questions": len(tous), "series": len(par_serie), "couverture_80": round(c80, 4),
                        "couverture_60": round(c60, 4)},
           "par_famille_descriptif": familles,
           "verdict": ("critère atteint" if critere else "critère non atteint") if valide else "PASSE NON VALIDE",
           "par_serie_descriptif": par_serie}
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "par_serie_descriptif"}, ensure_ascii=False, indent=1))
    return res


if __name__ == "__main__":
    principal()
