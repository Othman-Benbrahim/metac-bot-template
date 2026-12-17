"""Banc du comptage par l'historique (préenregistrement preenregistrements/comptage-historique.md, validé le
2026-12-17 à 22 h 06 ; précisions techniques écrites avant calcul). Questions fabriquées à partir de séries publiques
déjà collectées, jamais Metaculus. Aucun modèle de langue. Passe unique ; écrit registre/comptage-historique.json.

    python mise_au_point/comptage_historique.py
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import random
import sys
from bisect import bisect_left, bisect_right
from datetime import date, timedelta
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
REG = ICI / "registre"
SORTIE = REG / "comptage-historique.json"
FENETRE, MINI, POIDS_UNIF = 20, 5, 0.10
GRAINE = 20261217
DEBUT_QUOTIDIEN = date(2019, 1, 4)
MIN_QUESTIONS = 100


# ---------------------------------------------------------------- séries
def _csv(f: Path):
    op = gzip.open if f.suffix == ".gz" else open
    with op(f, "rt", encoding="utf-8") as h:
        yield from csv.DictReader(h)


def series() -> dict[str, dict]:
    """{nom: {"famille", "pas", "entier", "valeurs": {date ISO: valeur}}}."""
    S: dict[str, dict] = {}

    def ajouter(nom, famille, pas, entier, jour, v):
        s = S.setdefault(nom, {"famille": famille, "pas": pas, "entier": entier, "valeurs": {}})
        s["valeurs"][jour] = v

    for f in (REG / "feux-historique.csv", REG / "feux.csv"):
        if f.exists():
            for r in _csv(f):
                ajouter(f"feux:{r['pays']}", "feux", "jour", True, r["jour"], float(r["detections"]))
    f = REG / "alertes-ukraine.csv.gz"
    if f.exists():
        for r in _csv(f):
            ajouter(f"alertes:{r['oblast']}", "alertes", "jour", False, r["jour"], float(r["heures"]))
        for n_, s_ in S.items():
            if n_.startswith("alertes:"):
                s_["plafond"] = 24.0
    for f, cols in ((REG / "gdelt-manifestations.csv", ("manifestations", "emeutes")),
                    (REG / "gdelt-hostilites-ru.csv", ("agressions", "combats", "violence_masse"))):
        if f.exists():
            lignes = list(_csv(f))
            # un pays sans événement un jour COLLECTÉ n'a pas de ligne : ce jour vaut 0 (relecture) ; un jour absent du
            # fichier pour tous les pays est un trou de collecte (2025-06-14 au 2025-07-01) et reste sans valeur
            tous = sorted({r["jour"] for r in lignes})
            for pays in sorted({r["pays"] for r in lignes}):
                for c in cols:
                    for j in tous:
                        ajouter(f"gdelt:{c}:{pays}", "gdelt", "jour", True, j, 0.0)
            for r in lignes:
                for c in cols:
                    ajouter(f"gdelt:{c}:{r['pays']}", "gdelt", "jour", True, r["jour"], float(r[c]))
    f = REG / "ccc-manifestations.csv"
    if f.exists():
        for r in _csv(f):
            ajouter("ccc:evenements", "ccc", "mois", True, r["mois"], float(r["evenements"]))
    f = REG / "rougeole-cdc.csv"
    if f.exists():
        t = sorted((r["jour"], float(r["total"])) for r in _csv(f))
        for (j0, a), (j1, b) in zip(t[:-1], t[1:]):
            if 6 <= (date.fromisoformat(j1) - date.fromisoformat(j0)).days <= 8:
                ajouter("rougeole:cdc", "rougeole", "semaine", True, j1, b - a)
    return S


# ---------------------------------------------------------------- règle
def bornes(vals: list[float], entier: bool, plafond: float | None = None) -> tuple[float, float]:
    mn, mx = min(vals), max(vals)
    demi = (mx - mn) / 2 if mx > mn else max(1.0, 0.1 * mx)
    lo, hi = max(0.0, mn - demi), mx + demi
    if plafond is not None:
        hi = min(hi, plafond)
    if entier:
        lo, hi = math.ceil(lo), math.floor(hi)
        hi = max(hi, lo)
    return lo, hi


def cdf(vals: list[float], entier: bool, plafond: float | None = None):
    """(F, F_gauche) : F(x) = P(X ≤ x), F_gauche(x) = P(X < x) ; 90 % empirique sur les valeurs passées + 10 % uniforme
    sur [lo, hi] (entiers ou continu)."""
    s = sorted(vals)
    n = len(s)
    lo, hi = bornes(vals, entier, plafond)
    if entier:
        m = int(hi - lo + 1)

        def unif(x: float, strict: bool) -> float:
            k = math.ceil(x) - 1 if strict else math.floor(x)
            return 0.0 if k < lo else 1.0 if k >= hi else (k - lo + 1) / m
    else:
        def unif(x: float, strict: bool) -> float:
            return 0.0 if x < lo else 1.0 if x >= hi else (x - lo) / (hi - lo) if hi > lo else 1.0

    def F(x: float) -> float:
        return (1 - POIDS_UNIF) * bisect_right(s, x) / n + POIDS_UNIF * unif(x, False)

    def F_gauche(x: float) -> float:
        return (1 - POIDS_UNIF) * bisect_left(s, x) / n + POIDS_UNIF * (unif(x, True) if entier else unif(x, False))
    return F, F_gauche


def rang(vals: list[float], y: float, entier: bool, rng: random.Random, plafond: float | None = None) -> float:
    """Rang aléatoire (PIT randomisé) : u = F(y⁻) + V·(F(y) − F(y⁻)), pour les comptes entiers ET pour les heures
    d'alerte (valeurs groupées à 0 et à 24 : relecture indépendante)."""
    F, Fg = cdf(vals, entier, plafond)
    a, b = Fg(y), F(y)
    return a + rng.random() * (b - a)


# ---------------------------------------------------------------- dates des questions
def _suivant(pas: str, j: str) -> str:
    d = date.fromisoformat(j if pas != "mois" else j + "-01")
    if pas == "jour":
        return (d + timedelta(days=1)).isoformat()
    if pas == "semaine":
        return None   # semaine : valeur suivante de la série (relevés hebdomadaires), voir questions()
    y, m = (d.year + (d.month == 12), d.month % 12 + 1)
    return f"{y}-{m:02d}"


def questions(s: dict, dates_quotidiennes: list[str]) -> list[tuple[list[float], float, str, str, str]]:
    """(20 dernières valeurs, valeur au prochain pas, date de la question, date de la valeur jugée, date de la dernière
    valeur connue)."""
    V = s["valeurs"]
    cles = sorted(V)
    out = []
    if s["pas"] == "jour":
        pos = {j: i for i, j in enumerate(cles)}
        for q in dates_quotidiennes:                       # question posée le jour q : connu = jours < q
            i = bisect_right(cles, (date.fromisoformat(q) - timedelta(days=1)).isoformat()) - 1
            if i < 0:
                continue
            dernier = cles[i]
            if (date.fromisoformat(q) - date.fromisoformat(dernier)).days != 1:
                continue                                   # trou juste avant la question : pas de question
            if i + 1 < FENETRE:
                continue                                   # questionnée à partir de sa 21e valeur
            nxt = _suivant("jour", dernier)
            if nxt not in V:
                continue
            fen = cles[max(0, i + 1 - FENETRE):i + 1]
            out.append(([V[c] for c in fen], V[nxt], q, nxt, fen))
    else:
        for i in range(FENETRE, len(cles)):                # mois ou semaine : une question à chaque pas
            precedent, cible = cles[i - 1], cles[i]
            if s["pas"] == "mois" and _suivant("mois", precedent) != cible:
                continue
            fen = cles[max(0, i - FENETRE):i]
            if len(fen) < MINI:
                continue
            out.append(([V[c] for c in fen], V[cible], cible, cible, fen))
    return out


def principal() -> dict:
    S = series()
    fin = max(max(s["valeurs"]) for s in S.values() if s["pas"] == "jour")
    dates_q, d = [], DEBUT_QUOTIDIEN
    while d.isoformat() <= fin:
        dates_q.append(d.isoformat())
        d += timedelta(days=7)
    rng = random.Random(GRAINE)
    par_serie, ecartees, viol1, viol2 = {}, [], 0, 0
    set_q = set(dates_q)
    tous, par_famille = [], {}
    for nom in sorted(S):
        s = S[nom]
        Q = questions(s, dates_q)
        if len(Q) < MIN_QUESTIONS:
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
            us.append(rang(passe, y, s["entier"], rng, s.get("plafond")))
        c80 = sum(0.1 <= u <= 0.9 for u in us) / len(us)
        c60 = sum(0.2 <= u <= 0.8 for u in us) / len(us)
        par_serie[nom] = {"famille": s["famille"], "questions": len(us), "couverture_80": round(c80, 4), "couverture_60": round(c60, 4)}
        tous += us
        par_famille.setdefault(s["famille"], []).extend(us)
    c80 = sum(0.1 <= u <= 0.9 for u in tous) / max(1, len(tous))
    c60 = sum(0.2 <= u <= 0.8 for u in tous) / max(1, len(tous))
    familles = {f: {"questions": len(u), "couverture_80": round(sum(0.1 <= x <= 0.9 for x in u) / len(u), 4),
                    "couverture_60": round(sum(0.2 <= x <= 0.8 for x in u) / len(u), 4), "series": sum(1 for v in par_serie.values() if v["famille"] == f)}
                for f, u in par_famille.items()}
    critere = 0.75 <= c80 <= 0.85 and 0.55 <= c60 <= 0.65
    valide = viol1 == 0 and viol2 == 0 and bool(tous)
    res = {"preenregistrement": "preenregistrements/comptage-historique.md",
           "controles": {"1_aucune_valeur_posterieure": {"violations": viol1, "passe": viol1 == 0},
                         "2_dates_communes_pas_quotidien": {"dates": len(dates_q), "premiere": dates_q[0], "derniere": dates_q[-1],
                                                            "violations": viol2, "passe": viol2 == 0},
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
