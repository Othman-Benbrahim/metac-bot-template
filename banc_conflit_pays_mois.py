"""Banc « conflit pays-mois » (preenregistrements/conflit-pays-mois.md, 2026-12-02). Un seul passage.

Méthode reprise de micvittorio-unh/conflict-early-warning (MIT) : variables ViEWS, origine glissante, calibration
isotone, comparaison à la persistance et mesure à part des déclenchements ; adaptée aux pays-mois UCDP du dépôt et
comparée en plus à notre matrice d'enchaînements.

    uv run --with scikit-learn python banc_conflit_pays_mois.py
Sortie : registre/banc-conflit-pays-mois.json
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

UCDP = Path("registre/cartes/ucdp-pays-mois.csv")
VOISINS = Path("registre/voisins.json")
VILLES = Path("ecosystemes/villes.csv")
SORTIE = Path("registre/banc-conflit-pays-mois.json")
SEUIL = 25
ANNEES_TEST = range(2010, 2026)
GRAINE = 20261202


def mois_index(m: str) -> int:
    a, mo = m.split("-")
    return int(a) * 12 + int(mo) - 1


def etat(x: float) -> int:
    return 0 if x <= 0 else 1 if x < 25 else 2 if x < 1000 else 3


def charger():
    morts = defaultdict(float)
    pays = set()
    for r in csv.DictReader(UCDP.open(encoding="utf-8")):
        if r["source"] != "historique":
            continue
        pays.add(r["iso3"])
        morts[(r["iso3"], mois_index(r["mois"]))] += float(r["somme"] or 0)
    iso2_3 = {}
    for l in VILLES.open(encoding="utf-8"):
        if l.startswith("#") or l.startswith("variante"):
            continue
        c = l.rstrip("\n").split(",")
        if len(c) >= 3 and c[1] and c[2]:
            iso2_3.setdefault(c[1], c[2])
    v2 = json.loads(VOISINS.read_text(encoding="utf-8"))
    voisins = {iso2_3[a]: [iso2_3[b] for b in bs if b in iso2_3] for a, bs in v2.items() if a in iso2_3}
    return sorted(pays), morts, voisins


def panneau(pays, morts, voisins):
    debut, fin = mois_index("1989-01"), mois_index("2025-12")
    T = fin - debut + 1
    idx = {p: i for i, p in enumerate(pays)}
    D = np.zeros((len(pays), T))
    for (p, m), v in morts.items():
        if p in idx and debut <= m <= fin:
            D[idx[p], m - debut] = v
    # voisins : morts des voisins (pays UCDP seulement ; les autres comptent 0)
    N = np.zeros_like(D)
    for p, i in idx.items():
        for q in voisins.get(p, []):
            if q in idx:
                N[i] += D[idx[q]]
    L = np.log1p(D)
    def somme_glissante(X, k):
        c = np.cumsum(np.pad(X, ((0, 0), (k, 0))), axis=1)
        return c[:, k:] - c[:, :-k]
    s3, s12 = somme_glissante(D, 3), somme_glissante(D, 12)
    n3 = somme_glissante(N, 3)
    depuis = np.full_like(D, 120.0)
    for i in range(len(pays)):
        dernier = None
        for t in range(T):
            if D[i, t] > 0:
                dernier = t
            depuis[i, t] = min(120, t - dernier) if dernier is not None else 120
    lignes = []
    for i, p in enumerate(pays):
        for t in range(T - 1):
            x = [L[i, t], math.log1p(s3[i, t]), math.log1p(s12[i, t]), float(s12[i, t] > 0), depuis[i, t],
                 0.5 ** (depuis[i, t] / 6), math.log1p(N[i, t]), math.log1p(n3[i, t]),
                 math.log1p(s3[i, t] / 3) - math.log1p(s12[i, t] / 12)]
            ancien_12 = s12[i, t] == 0
            lignes.append((p, debut + t, x, int(D[i, t + 1] >= SEUIL), etat(D[i, t]), D[i, t] >= SEUIL, ancien_12))
    return lignes


def mesures(y, p):
    from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
    y, p = np.asarray(y), np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    o = {"n": int(len(y)), "positifs": int(y.sum()), "brier": float(brier_score_loss(y, p))}
    if 0 < y.sum() < len(y):
        o.update(log_loss=float(log_loss(y, p)), auc=float(roc_auc_score(y, p)),
                 ap=float(average_precision_score(y, p)))
    return {k: (round(v, 5) if isinstance(v, float) else v) for k, v in o.items()}


def main() -> int:
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    pays, morts, voisins = charger()
    lignes = panneau(pays, morts, voisins)
    X = np.array([l[2] for l in lignes]); y = np.array([l[3] for l in lignes])
    t = np.array([l[1] for l in lignes]); st = np.array([l[4] for l in lignes])
    pers = np.array([float(l[5]) for l in lignes]); onset = np.array([l[6] for l in lignes])
    pays_l = np.array([l[0] for l in lignes])
    pred = {k: np.full(len(y), np.nan) for k in ("P", "M", "L", "G")}
    for an in ANNEES_TEST:
        m0 = an * 12
        tr = t <= m0 - 2              # cible (t+1) connue avant janvier de l'année de test
        te = (t >= m0 - 1) & (t <= m0 + 10)   # prédictions faites fin déc. (an-1) à fin nov. (an) : cibles de l'année
        if not te.any():
            continue
        pred["P"][te] = pers[te]
        freq = {s: (y[tr & (st == s)].mean() if (tr & (st == s)).any() else y[tr].mean()) for s in range(4)}
        pred["M"][te] = [freq[s] for s in st[te]]
        lr = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)).fit(X[tr], y[tr])
        pred["L"][te] = lr.predict_proba(X[te])[:, 1]
        g = CalibratedClassifierCV(HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05,
                                                                  l2_regularization=1.0, random_state=0),
                                   method="isotonic", cv=3).fit(X[tr], y[tr])
        pred["G"][te] = g.predict_proba(X[te])[:, 1]
        print(f"{an} : {int(te.sum())} pays-mois", flush=True)
    ok = ~np.isnan(pred["G"])
    res = {"meta": {"calcule_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                    "pays": len(pays), "pays_mois_testes": int(ok.sum()), "seuil_morts": SEUIL,
                    "annees_test": [ANNEES_TEST.start, ANNEES_TEST.stop - 1],
                    "source": "registre/cartes/ucdp-pays-mois.csv (historique)"}}
    for nom, masque in (("tous", ok), ("declenchements", ok & onset)):
        res[nom] = {k: mesures(y[masque], pred[k][masque]) for k in pred}
    # bootstrap par blocs de pays : différence de Brier G − M (tous)
    rng = np.random.default_rng(GRAINE)
    liste = np.unique(pays_l[ok])
    par_pays = {p: np.where(ok & (pays_l == p))[0] for p in liste}
    diffs = []
    for _ in range(1000):
        tir = rng.choice(liste, size=len(liste), replace=True)
        ii = np.concatenate([par_pays[p] for p in tir])
        diffs.append(np.mean((pred["G"][ii] - y[ii]) ** 2) - np.mean((pred["M"][ii] - y[ii]) ** 2))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    d = float(np.mean((pred["G"][ok] - y[ok]) ** 2) - np.mean((pred["M"][ok] - y[ok]) ** 2))
    res["critere_principal"] = {"diff_brier_G_moins_M": round(d, 6), "ic95": [round(float(lo), 6), round(float(hi), 6)],
                                "atteint": bool(hi < 0)}
    dec = res["declenchements"]
    res["critere_secondaire"] = {"ap_G": dec["G"].get("ap"), "ap_M": dec["M"].get("ap"),
                                 "G_superieur": (dec["G"].get("ap") or 0) > (dec["M"].get("ap") or 0)}
    # calibration de G par déciles
    q = np.quantile(pred["G"][ok], np.linspace(0, 1, 11))
    cal = []
    for a, b in zip(q[:-1], q[1:]):
        m = ok & (pred["G"] >= a) & (pred["G"] <= b)
        if m.any():
            cal.append({"p_moyen": round(float(pred["G"][m].mean()), 4), "frequence": round(float(y[m].mean()), 4),
                        "n": int(m.sum())})
    res["calibration_G"] = cal
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("meta", "critere_principal", "critere_secondaire")}, ensure_ascii=False,
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
