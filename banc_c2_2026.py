"""Confirmer C2 sur 2026 (preenregistrements/c2-confirmation-2026.md, validé par l'auteur le 2026-12-14 à 6 h 43).

Partie A : un seul passage, mois T de janvier 2026 au dernier mois des chiffres UCDP provisoires, cible = au moins 25 morts
de violence d'État (UCDP catégorie 1) au mois T, C2 figé (views-candidats.md), appris sur les cibles connues jusqu'à
décembre 2024, VIEWS = publication dont les données s'arrêtent à T−1 (étalon, jamais une entrée). Intervalle à 95 % par
rééchantillonnage des pays, 2 000 tirages, graine 20261214. Verdict : banc_views.verdict (marge +0,002).
Le même module sert à la prévision affichée sur l'Atlas (brique_c2.py) : même modèle, même règle d'apprentissage.

    uv run --with scikit-learn==1.5.2 python banc_c2_2026.py
Sortie : registre/banc-c2-2026-a.json (scores seulement ; les données VIEWS restent sur le serveur).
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
import banc_views_candidats as bvc

SORTIE = Path("registre/banc-c2-2026-a.json")
ANNEE = 2026
GRAINE = 20261214
DEBUT = bc.mois_index("1989-01")
SOURCES = {"historique", "cumul_annee", "mois"}      # une seule ligne par pays et par mois (lecture_cartes, priorités)


def lecture_a_jour() -> bool:
    """Le CSV UCDP a-t-il été relu avec la façon de lire actuelle (cartes/ucdp.yaml, priorité corrigée le 14/12) ?"""
    import yaml
    import lecture_cartes as lc
    f = Path("registre/cartes/ucdp-lecture.txt")
    spec = yaml.safe_load(Path("cartes/ucdp.yaml").read_text(encoding="utf-8"))
    return f.exists() and f.read_text(encoding="utf-8").strip() == lc.empreinte_lecture(spec)


def fin_donnees() -> int:
    return max(bc.mois_index(r["mois"]) for r in csv.DictReader(bc.UCDP.open(encoding="utf-8")) if r["source"] in SOURCES)


def panneaux(pays: list[str], voisins: dict, fin: int, an_provisoire: int | None = ANNEE) -> dict[str, np.ndarray]:
    """Comme banc_views_candidats.panneaux, mais jusqu'au dernier mois des chiffres provisoires.
    an_provisoire = 2026 (partie A) : définitif avant 2026, provisoire (UCDP Candidate) à partir de 2026.
    an_provisoire = None (prévision affichée) : définitif tant qu'il existe, provisoire au-delà."""
    idx = {p: i for i, p in enumerate(pays)}
    if an_provisoire is None:
        an_mois = max(bc.mois_index(r["mois"]) for r in csv.DictReader(bc.UCDP.open(encoding="utf-8"))
                      if r["source"] == "historique") + 1
    else:
        an_mois = an_provisoire * 12
    M = {k: np.zeros((len(pays), fin - DEBUT + 1)) for k in ("tot", "sb", "ns", "os")}
    col = {"tot": "somme", "sb": "somme_categorie_1", "ns": "somme_categorie_2", "os": "somme_categorie_3"}
    for r in csv.DictReader(bc.UCDP.open(encoding="utf-8")):
        if r["source"] not in SOURCES or r["iso3"] not in idx:
            continue
        m = bc.mois_index(r["mois"])
        if r["source"] == "historique" and m >= an_mois:
            continue
        if r["source"] != "historique" and m < an_mois:
            continue                                    # avant : UCDP définitif seulement, comme dans le banc
        if DEBUT <= m <= fin:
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


def jeu(M: dict, n_pays: int):
    T = M["sb"].shape[1]
    X, Y, TT, PI = [], [], [], []
    for t in range(T):
        c1, _ = bvc.lignes_candidats(M, t)
        X.append(c1)
        Y.append((M["sb"][:, t + 1] >= bc.SEUIL).astype(int) if t + 1 < T else np.full(n_pays, -1))
        TT.append(np.full(n_pays, DEBUT + t))
        PI.append(np.arange(n_pays))
    return np.vstack(X), np.concatenate(Y), np.concatenate(TT), np.concatenate(PI)


def c2(X, Y):
    """C2 figé (views-candidats.md)."""
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.ensemble import HistGradientBoostingClassifier
    return CalibratedClassifierCV(HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, l2_regularization=1.0,
                                                                 random_state=0), method="isotonic", cv=3).fit(X, Y)


def mois_manquants(fin: int, depuis: int) -> list[str]:
    """Mois sans aucune ligne dans le CSV UCDP (tous les pays compteraient zéro sans le dire)."""
    vus = {bc.mois_index(r["mois"]) for r in csv.DictReader(bc.UCDP.open(encoding="utf-8")) if r["source"] in SOURCES}
    return [bv.mois_str(m) for m in range(depuis, fin + 1) if m not in vus]


def apprendre(an: int = ANNEE, an_provisoire: int | None = ANNEE):
    """Modèle et données : cibles connues jusqu'à décembre an−2 (règle du banc)."""
    pays, _, voisins = bc.charger()
    fin = fin_donnees()
    M = panneaux(pays, voisins, fin, an_provisoire)
    X, Y, TT, PI = jeu(M, len(pays))
    tr = (TT <= (an - 1) * 12 - 2) & (Y >= 0)
    return pays, M, fin, X, Y, TT, PI, c2(X[tr], Y[tr])


def intervalle(par_pays: dict[str, list[float]], alpha: float = 0.05) -> tuple[float, float, float]:
    P = sorted(par_pays)
    tout = [x for p in P for x in par_pays[p]]
    rng = random.Random(GRAINE)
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


def main() -> int:
    if SORTIE.exists():
        print("déjà calculé (un seul passage) :", SORTIE)
        return 0
    if not lecture_a_jour():
        print("CSV UCDP lu avec une ancienne façon de lire : relancer lecture_cartes d'abord (rien calculé)")
        return 1
    manque = mois_manquants(fin_donnees(), ANNEE * 12)
    if manque:
        print(f"mois de {ANNEE} absents du CSV UCDP : {manque} (rien calculé)")
        return 1
    pubs = bv.choisir_publications(json.loads((bv.VIEWS / "publications.json").read_text(encoding="utf-8")))
    pays, M, fin, X, Y, TT, PI, mod = apprendre()
    m0 = ANNEE * 12
    te = (TT >= m0 - 1) & (TT <= fin - 1)
    idx_te = np.nonzero(te)[0]
    p2 = mod.predict_proba(X[te])[:, 1]
    R, cache, sans_views = [], {}, set()
    for k, i in enumerate(idx_te):
        info, cible = bv.mois_str(int(TT[i])), bv.mois_str(int(TT[i]) + 1)
        pub = pubs.get(info)
        if pub is None:
            sans_views.add(cible)
            continue
        if pub["publication"] not in cache:
            f = bv.VIEWS / f"{pub['publication']}.csv.gz"
            cache[pub["publication"]] = bv.lire_dich(f, cible) if f.exists() else {}
        v = cache[pub["publication"]].get(pays[PI[i]])
        if v is None:
            continue
        j = int(TT[i]) - DEBUT
        R.append((pays[PI[i]], cible, int(Y[i]), float(p2[k]), v, float(M["sb"][PI[i], j] >= bc.SEUIL)))
    mois_gardes = sorted({r[1] for r in R})
    mois_retires = sorted(sans_views | ({bv.mois_str(t + 1) for t in range(m0 - 1, fin)} - set(mois_gardes)))
    yy = [r[2] for r in R]
    out = {"preenregistrement": "preenregistrements/c2-confirmation-2026.md (partie A)",
           "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
           "verite": "UCDP Candidate (chiffres provisoires), violence d'État ≥ 25 morts",
           "dernier_mois_ucdp": bv.mois_str(fin), "alpha": 0.05, "graine": GRAINE, "tirages": bv.TIRAGES,
           "lecture_ucdp": Path("registre/cartes/ucdp-lecture.txt").read_text(encoding="utf-8").strip(),
           "fichiers_ucdp": [{k: r[k] for k in ("role", "url", "lu_le", "sha256")}
                             for r in csv.DictReader(Path("registre/cartes/references.csv").open(encoding="utf-8"))
                             if r["carte"] == "ucdp"],
           "mois_gardes": mois_gardes, "mois_retires": mois_retires, "pays_mois": len(R), "pays": len({r[0] for r in R}),
           "positifs": int(sum(yy)),
           "brier": {"C2": bv.brier(yy, [r[3] for r in R]), "views": bv.brier(yy, [r[4] for r in R]),
                     "persistance": bv.brier(yy, [r[5] for r in R])}}
    if not R:
        out["verdict"] = "incalculable (aucune publication VIEWS pour ces mois)"
    else:
        pv, pq = {}, {}
        for r in R:
            pv.setdefault(r[0], []).append((r[3] - r[2]) ** 2 - (r[4] - r[2]) ** 2)
            pq.setdefault(r[0], []).append((r[3] - r[2]) ** 2 - (r[5] - r[2]) ** 2)
        m, lo, hi = intervalle(pv)
        mq, loq, hiq = intervalle(pq)
        out |= {"ecart_moins_views": round(m, 5), "intervalle_95": [round(lo, 5), round(hi, 5)], "verdict": bv.verdict(hi),
                "ecart_moins_persistance": round(mq, 5), "intervalle_persistance": [round(loq, 5), round(hiq, 5)],
                "calibration": {"C2": bvc.calibration(yy, [r[3] for r in R]), "views": bvc.calibration(yy, [r[4] for r in R])}}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "calibration"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
