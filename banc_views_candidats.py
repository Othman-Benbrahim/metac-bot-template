"""Rattraper VIEWS : trois candidats fixés d'avance (preenregistrements/views-candidats.md, validé par l'auteur le
2026-12-13 à 19 h 11). Un seul passage. Même évaluation que l'étalon (banc_views.py, amendement option a) :
violence d'État (UCDP catégorie 1), au moins 25 morts au mois T, janvier 2022 à décembre 2025, apprentissage sur les
cibles connues jusqu'à décembre Y−2, VIEWS = publication dont les données s'arrêtent à T−1.

- C1 : régression logistique ; les 9 variables de la brique recalculées sur la violence d'État (voisins compris),
       plus le total des trois types (mois t, 12 mois).
- C2 : gradient boosting calibré (modèle « G » du banc conflit pays-mois) sur les variables de C1.
- C3 : C2 plus les deux autres types séparés (entre groupes armés, contre les civils : mois t et 12 mois) et le total
       des voisins (mois t).
Intervalle à 98,33 % (Bonferroni sur 3 candidats), rééchantillonnage des pays, 2 000 tirages, graine 20261213.

    uv run --with scikit-learn==1.5.2 python banc_views_candidats.py
Sortie : registre/banc-views-candidats.json (scores seulement).
"""
from __future__ import annotations

import csv
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import banc_conflit_pays_mois as bc
import banc_views as bv
import brique_conflit as bq

SORTIE = Path("registre/banc-views-candidats.json")
DEBUT, FIN = bc.mois_index("1989-01"), bc.mois_index("2025-12")
ALPHA = 0.05 / 3


def panneaux(pays: list[str], voisins: dict) -> dict[str, np.ndarray]:
    """Matrices pays × mois (1989-01 à 2025-12) : total, État (1), entre groupes (2), contre les civils (3)."""
    idx = {p: i for i, p in enumerate(pays)}
    M = {k: np.zeros((len(pays), FIN - DEBUT + 1)) for k in ("tot", "sb", "ns", "os")}
    col = {"tot": "somme", "sb": "somme_categorie_1", "ns": "somme_categorie_2", "os": "somme_categorie_3"}
    for r in csv.DictReader(bc.UCDP.open(encoding="utf-8")):
        if r["source"] != "historique" or r["iso3"] not in idx:
            continue
        m = bc.mois_index(r["mois"])
        if DEBUT <= m <= FIN:
            for k, c in col.items():
                M[k][idx[r["iso3"]], m - DEBUT] += float(r[c] or 0)
    for k in ("tot", "sb"):
        N = np.zeros_like(M[k])
        for p, i in idx.items():
            for q in voisins.get(p, []):
                if q in idx:
                    N[i] += M[k][idx[q]]
        M["N" + k] = N
    return M


def lignes_candidats(M: dict, t: int) -> tuple[np.ndarray, np.ndarray]:
    """Variables C1 et C3 de tous les pays à la fin du mois d'indice t (relatif à 1989-01)."""
    def s(X, k):
        return X[:, max(0, t - k + 1):t + 1].sum(axis=1)
    base = bq.variables(M["sb"], M["Nsb"], t)                       # 9 variables sur la violence d'État
    c1 = np.column_stack([base, np.log1p(M["tot"][:, t]), np.log1p(s(M["tot"], 12))])
    c3 = np.column_stack([c1, np.log1p(M["ns"][:, t]), np.log1p(s(M["ns"], 12)), np.log1p(M["os"][:, t]),
                          np.log1p(s(M["os"], 12)), np.log1p(M["Ntot"][:, t])])
    return c1, c3


def intervalle(par_pays: dict[str, list[float]], alpha: float = ALPHA) -> tuple[float, float, float]:
    P = sorted(par_pays)
    tout = [x for p in P for x in par_pays[p]]
    rng = random.Random(bv.GRAINE)
    b = []
    for _ in range(bv.TIRAGES):
        s_ = n = 0
        for _ in P:
            L = par_pays[P[rng.randrange(len(P))]]
            s_ += sum(L)
            n += len(L)
        b.append(s_ / n)
    b.sort()
    return sum(tout) / len(tout), b[int(alpha / 2 * bv.TIRAGES)], b[int((1 - alpha / 2) * bv.TIRAGES) - 1]


def calibration(y, p, n=10) -> list[dict]:
    y, p = np.asarray(y, float), np.asarray(p, float)
    bornes = np.quantile(p, np.linspace(0, 1, n + 1))
    out = []
    for a, b in zip(bornes[:-1], bornes[1:]):
        m = (p >= a) & (p <= b)
        if m.any():
            out.append({"prevu": round(float(p[m].mean()), 4), "observe": round(float(y[m].mean()), 4), "n": int(m.sum())})
    return out


def main() -> int:
    if SORTIE.exists():
        print("déjà calculé (un seul passage) :", SORTIE)
        return 0
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    pubs = bv.choisir_publications(json.loads((bv.VIEWS / "publications.json").read_text(encoding="utf-8")))
    pays, _, voisins = bc.charger()
    M = panneaux(pays, voisins)
    T = M["sb"].shape[1]
    X1, X3, Y, TT, PI = [], [], [], [], []
    for t in range(T - 1):
        c1, c3 = lignes_candidats(M, t)
        X1.append(c1)
        X3.append(c3)
        Y.append((M["sb"][:, t + 1] >= bc.SEUIL).astype(int))
        TT.append(np.full(len(pays), DEBUT + t))
        PI.append(np.arange(len(pays)))
    X1, X3 = np.vstack(X1), np.vstack(X3)
    Y, TT, PI = np.concatenate(Y), np.concatenate(TT), np.concatenate(PI)
    # brique actuelle de l'étalon (amendement option a) : variables du total, cible violence d'État
    pays_b, morts_b, vois_b = bc.charger()
    lb = bc.panneau(pays_b, morts_b, vois_b)
    XB = {(l[0], l[1]): l[2] for l in lb}
    intens = M["sb"][:, :bc.mois_index("2021-12") - DEBUT + 1].mean(axis=1)
    R = []        # (pays, cible, y, brique, C1, C2, C3, views, persistance)
    for an in bv.ANNEES:
        m0 = an * 12
        tr = TT <= (an - 1) * 12 - 2
        te = (TT >= m0 - 1) & (TT <= m0 + 10)
        c1 = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)).fit(X1[tr], Y[tr])
        def gb(X):
            return CalibratedClassifierCV(HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05,
                                                                         l2_regularization=1.0, random_state=0),
                                          method="isotonic", cv=3).fit(X[tr], Y[tr])
        c2, c3 = gb(X1), gb(X3)
        idx_te = np.nonzero(te)[0]
        p1, p2, p3 = c1.predict_proba(X1[te])[:, 1], c2.predict_proba(X1[te])[:, 1], c3.predict_proba(X3[te])[:, 1]
        # brique (variables du total) réapprise sur la même cible et la même période
        trb = [(pays[PI[i]], int(TT[i])) for i in np.nonzero(tr)[0]]
        xb = np.array([XB[k] for k in trb])
        brq = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)).fit(xb, Y[tr])
        pb = brq.predict_proba(np.array([XB[(pays[PI[i]], int(TT[i]))] for i in idx_te]))[:, 1]
        cache = {}
        for k, i in enumerate(idx_te):
            info, cible = bv.mois_str(int(TT[i])), bv.mois_str(int(TT[i]) + 1)
            pub = pubs.get(info)
            if pub is None:
                continue
            if pub["publication"] not in cache:
                f = bv.VIEWS / f"{pub['publication']}.csv.gz"
                cache[pub["publication"]] = bv.lire_dich(f, cible) if f.exists() else {}
            v = cache[pub["publication"]].get(pays[PI[i]])
            if v is None:
                continue
            j = int(TT[i]) - DEBUT
            R.append((pays[PI[i]], cible, int(Y[i]), float(pb[k]), float(p1[k]), float(p2[k]), float(p3[k]), v,
                      float(M["sb"][PI[i], j] >= bc.SEUIL), float(intens[PI[i]])))
        print(f"{an} : {sum(1 for r in R if r[1].startswith(str(an)))} pays-mois", flush=True)
    yy = [r[2] for r in R]
    noms = {"brique": 3, "C1": 4, "C2": 5, "C3": 6, "views": 7, "persistance": 8}
    out = {"preenregistrement": "preenregistrements/views-candidats.md",
           "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "pays_mois": len(R),
           "pays": len({r[0] for r in R}), "positifs": int(sum(yy)),
           "brier": {k: bv.brier(yy, [r[c] for r in R]) for k, c in noms.items()}, "candidats": {}}
    for k in ("C1", "C2", "C3"):
        c = noms[k]
        pp, pb_, pq = {}, {}, {}
        for r in R:
            pp.setdefault(r[0], []).append((r[c] - r[2]) ** 2 - (r[7] - r[2]) ** 2)
            pb_.setdefault(r[0], []).append((r[c] - r[2]) ** 2 - (r[3] - r[2]) ** 2)
            pq.setdefault(r[0], []).append((r[c] - r[2]) ** 2 - (r[8] - r[2]) ** 2)
        m, lo, hi = intervalle(pp)
        mb, lob, hib = intervalle(pb_)
        mq, loq, hiq = intervalle(pq)
        out["candidats"][k] = {"ecart_moins_views": round(m, 5), "intervalle_98_3": [round(lo, 5), round(hi, 5)],
                               "verdict": bv.verdict(hi),
                               "ecart_moins_brique": round(mb, 5), "intervalle_brique": [round(lob, 5), round(hib, 5)],
                               "ecart_moins_persistance": round(mq, 5), "intervalle_persistance": [round(loq, 5), round(hiq, 5)]}
    tiennent = [k for k in ("C1", "C2", "C3") if out["candidats"][k]["verdict"] != "ne tient pas"]
    out["meilleur_qui_tient"] = min(tiennent, key=lambda k: out["brier"][k]) if tiennent else None
    out["calibration"] = {k: calibration(yy, [r[noms[k]] for r in R]) for k in ("brique", "C1", "C2", "C3", "views")}
    groupes = {"calme (0 mort par mois en moyenne)": lambda x: x == 0, "bas (moins de 5)": lambda x: 0 < x < 5,
               "moyen (5 à 50)": lambda x: 5 <= x < 50, "haut (50 et plus)": lambda x: x >= 50}
    out["par_intensite"] = {g: {"pays_mois": sum(1 for r in R if f(r[9])),
                                **{k: bv.brier([r[2] for r in R if f(r[9])], [r[noms[k]] for r in R if f(r[9])])
                                   for k in noms}} for g, f in groupes.items() if any(f(r[9]) for r in R)}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "calibration"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
