"""Étalon VIEWS : notre brique de conflit face aux prévisions VIEWS (Uppsala / PRIO) faites à l'avance
(preenregistrements/etalon-views.md, validé par l'auteur le 2026-12-13 à 17 h 35). Un seul passage.

VIEWS n'est qu'un étalon, jamais une entrée. Cible : au moins 25 morts (violence d'État, UCDP GED définitif) dans le pays
au mois T, janvier 2022 à décembre 2025. VIEWS : la publication dont les données s'arrêtent à T−1, sa probabilité
« dich » (au moins 25 morts par pays-mois, documentation du modèle) pour le mois T. Brique : la régression logistique
du banc conflit pays-mois, réapprise pour chaque année Y sur les cibles connues jusqu'à décembre Y−2.

    uv run --with "scikit-learn==1.5.2" python banc_views.py
Sortie : registre/banc-views.json (scores seulement ; les données VIEWS restent sur le serveur).
"""
from __future__ import annotations

import csv
import gzip
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import banc_conflit_pays_mois as bc

VIEWS = Path.home() / "donnees" / "views"
SORTIE = Path("registre/banc-views.json")
ANNEES = (2022, 2023, 2024, 2025)
COLONNES_DICH = ("main_dich", "sc_cm_sb_dich_main")
MARGE, TIRAGES, GRAINE = 0.002, 2000, 20261213


def mois_str(i: int) -> str:
    return f"{i // 12}-{i % 12 + 1:02d}"


def morts_etat() -> dict:
    """Violence d'État seule (UCDP catégorie 1, « state-based ») par (pays ISO3, indice de mois) : la cible de VIEWS
    (amendement du 2026-12-13, 18 h 43, option a)."""
    out = {}
    for r in csv.DictReader(bc.UCDP.open(encoding="utf-8")):
        if r["source"] == "historique":
            k = (r["iso3"], bc.mois_index(r["mois"]))
            out[k] = out.get(k, 0.0) + float(r["somme_categorie_1"] or 0)
    return out


def choisir_publications(pubs: list[dict]) -> dict[str, dict]:
    """Mois des dernières données → publication ; à égalité, la plus récemment sortie."""
    out = {}
    for p in sorted(pubs, key=lambda p: (p["donnees_jusqu_a"], p["sortie"])):
        out[p["donnees_jusqu_a"]] = p
    return out


def lire_dich(f: Path, mois: str) -> dict[str, float]:
    out = {}
    with gzip.open(f, "rt", encoding="utf-8") as h:
        for r in csv.DictReader(h):
            if r["mois"] == mois and r["colonne"] in COLONNES_DICH:
                out[r["pays"]] = float(r["valeur"])
    return out


def intervalle(par_pays: dict[str, list[float]], tirages: int = TIRAGES, graine: int = GRAINE) -> tuple[float, float, float]:
    """Moyenne de l'écart par pays-mois, et intervalle à 95 % par rééchantillonnage des PAYS."""
    P = sorted(par_pays)
    tout = [x for p in P for x in par_pays[p]]
    rng = random.Random(graine)
    b = []
    for _ in range(tirages):
        s = n = 0
        for _ in P:
            L = par_pays[P[rng.randrange(len(P))]]
            s += sum(L)
            n += len(L)
        b.append(s / n)
    b.sort()
    return sum(tout) / len(tout), b[int(0.025 * tirages)], b[int(0.975 * tirages) - 1]


def verdict(haut: float) -> str:
    return "meilleure" if haut < 0 else "tient la route" if haut < MARGE else "ne tient pas"


def brier(y, p) -> float:
    y, p = np.asarray(y, float), np.asarray(p, float)
    return round(float(np.mean((p - y) ** 2)), 5)


def main() -> int:
    if SORTIE.exists():
        print("déjà calculé (un seul passage) :", SORTIE)
        return 0
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    pubs = choisir_publications(json.loads((VIEWS / "publications.json").read_text(encoding="utf-8")))
    pays, morts, voisins = bc.charger()
    lignes = bc.panneau(pays, morts, voisins)
    X = np.array([l[2] for l in lignes])
    t = np.array([l[1] for l in lignes]); st = np.array([l[4] for l in lignes])
    onset = np.array([l[6] for l in lignes])
    # amendement (option a) : cible et persistance sur la violence d'État seule ; variables inchangées (total)
    E = morts_etat()
    y = np.array([int(E.get((l[0], l[1] + 1), 0.0) >= bc.SEUIL) for l in lignes])
    pers = np.array([float(E.get((l[0], l[1]), 0.0) >= bc.SEUIL) for l in lignes])
    pl = np.array([l[0] for l in lignes])
    R = []                                             # (pays, cible, y, brique, views, matrice, persistance, déclenchement)
    manquants = []
    for an in ANNEES:
        m0 = an * 12
        tr = t <= (an - 1) * 12 - 2                    # cibles connues jusqu'à décembre (an − 2)
        te = (t >= m0 - 1) & (t <= m0 + 10)
        lr = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)).fit(X[tr], y[tr])
        pL = lr.predict_proba(X[te])[:, 1]
        freq = {s: (y[tr & (st == s)].mean() if (tr & (st == s)).any() else y[tr].mean()) for s in range(4)}
        cache = {}
        for k, i in enumerate(np.nonzero(te)[0]):
            info, cible = mois_str(int(t[i])), mois_str(int(t[i]) + 1)
            pub = pubs.get(info)
            if pub is None:
                manquants.append(cible)
                continue
            if pub["publication"] not in cache:
                f = VIEWS / f"{pub['publication']}.csv.gz"
                cache[pub["publication"]] = lire_dich(f, cible) if f.exists() else {}
            v = cache[pub["publication"]].get(str(pl[i]))
            if v is None:
                continue
            R.append((str(pl[i]), cible, int(y[i]), float(pL[k]), v, float(freq[int(st[i])]), float(pers[i]), bool(onset[i])))
        print(f"{an} : {sum(1 for r in R if r[1].startswith(str(an)))} pays-mois comparés", flush=True)
    yy = [r[2] for r in R]
    par_pays = {}
    for r in R:
        par_pays.setdefault(r[0], []).append((r[3] - r[2]) ** 2 - (r[4] - r[2]) ** 2)
    m, bas, haut = intervalle(par_pays)
    D = [r for r in R if r[7]]
    out = {"preenregistrement": "preenregistrements/etalon-views.md (amendement du 2026-12-13, 18 h 43, option a)",
           "cible": "au moins 25 morts de violence d'État (UCDP catégorie 1) au mois T",
           "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
           "pays_mois": len(R), "pays": len(par_pays), "mois": len({r[1] for r in R}), "positifs": int(sum(yy)),
           "mois_sans_publication": sorted(set(manquants)),
           "brier": {"brique": brier(yy, [r[3] for r in R]), "views": brier(yy, [r[4] for r in R]),
                     "matrice": brier(yy, [r[5] for r in R]), "persistance": brier(yy, [r[6] for r in R])},
           "ecart_brique_moins_views": round(m, 5), "intervalle_95": [round(bas, 5), round(haut, 5)],
           "verdict": verdict(haut),
           "declenchements": {"n": len(D), "positifs": int(sum(r[2] for r in D)),
                              "brier_brique": brier([r[2] for r in D], [r[3] for r in D]) if D else None,
                              "brier_views": brier([r[2] for r in D], [r[4] for r in D]) if D else None}}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
