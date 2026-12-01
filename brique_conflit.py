"""Brique « conflit pays-mois » en conditions réelles (preenregistrements/brique-conflit-prospective.md, 2026-12-02).

Modèle : la régression logistique du banc conflit pays-mois (même variables ViEWS ; preenregistrements/
conflit-pays-mois.md), apprise sur l'UCDP définitif 1989-2025. Chaque mois, après la lecture des cartes :
- `prevoir` : pour chaque pays, probabilité d'au moins 25 morts UCDP le mois suivant le dernier mois connu (événements
  candidats 2026 compris : c'est ce qu'on a en temps réel) ; journal append-only ;
- `noter` : quand le mois visé est publié, Brier de la brique, de la persistance et de la matrice d'enchaînements.
Rien n'est posté sur Metaculus. Pure numpy à l'exécution (coefficients dans registre/brique-conflit/modele.json).

    uv run --with "scikit-learn==1.5.2" python brique_conflit.py entrainer
    python brique_conflit.py prevoir
    python brique_conflit.py noter
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

UCDP = Path("registre/cartes/ucdp-pays-mois.csv")
VOISINS = Path("registre/voisins.json")
VILLES = Path("ecosystemes/villes.csv")
DOSSIER = Path("registre/brique-conflit")
MODELE = DOSSIER / "modele.json"
JOURNAL = DOSSIER / "previsions.jsonl"
SCORES = DOSSIER / "scores.json"
CARTE = DOSSIER / "carte.json"          # lu par la carte de lecteur-local
SEUIL = 25
PRIORITE = {"mois": 0, "cumul_annee": 1, "historique": 2}
VARIABLES = ["log_morts", "log_3m", "log_12m", "un_mort_12m", "mois_depuis", "decroissance", "log_voisins",
             "log_voisins_3m", "tendance"]


def mi(m: str) -> int:
    a, mo = m.split("-")
    return int(a) * 12 + int(mo) - 1


def im(i: int) -> str:
    return f"{i // 12}-{i % 12 + 1:02d}"


def etat(x: float) -> int:
    return 0 if x <= 0 else 1 if x < 25 else 2 if x < 1000 else 3


def lire(sources=("historique",)) -> tuple[dict, dict, dict]:
    """morts[(iso3, mois)] selon la priorité des sources ; noms ; voisins ISO3."""
    choix: dict = {}
    noms = {}
    for r in csv.DictReader(UCDP.open(encoding="utf-8")):
        if r["source"] not in sources:
            continue
        k = (r["iso3"], mi(r["mois"]))
        noms[r["iso3"]] = r["pays_source"]
        rang = PRIORITE.get(r["source"], 9)
        if k not in choix or rang < choix[k][0]:
            choix[k] = (rang, float(r["somme"] or 0))
    iso2_3 = {}
    for l in VILLES.open(encoding="utf-8"):
        c = l.rstrip("\n").split(",")
        if l.startswith(("#", "variante")) or len(c) < 3:
            continue
        iso2_3.setdefault(c[1], c[2])
    v2 = json.loads(VOISINS.read_text(encoding="utf-8"))
    voisins = {iso2_3[a]: [iso2_3[b] for b in bs if b in iso2_3] for a, bs in v2.items() if a in iso2_3}
    return {k: v for k, (_, v) in choix.items()}, noms, voisins


def matrices(morts: dict, pays: list[str], voisins: dict, debut: int, fin: int):
    idx = {p: i for i, p in enumerate(pays)}
    T = fin - debut + 1
    D = np.zeros((len(pays), T))
    for (p, m), v in morts.items():
        if p in idx and debut <= m <= fin:
            D[idx[p], m - debut] = v
    N = np.zeros_like(D)
    for p, i in idx.items():
        for q in voisins.get(p, []):
            if q in idx:
                N[i] += D[idx[q]]
    return D, N


def variables(D: np.ndarray, N: np.ndarray, t: int) -> np.ndarray:
    """Une ligne par pays, à la fin du mois d'indice t (mêmes définitions que banc_conflit_pays_mois.py)."""
    def s(X, k):
        return X[:, max(0, t - k + 1):t + 1].sum(axis=1)
    s3, s12, n3 = s(D, 3), s(D, 12), s(N, 3)
    depuis = np.full(D.shape[0], 120.0)
    for i in range(D.shape[0]):
        nz = np.nonzero(D[i, :t + 1] > 0)[0]
        if len(nz):
            depuis[i] = min(120, t - nz[-1])
    return np.column_stack([np.log1p(D[:, t]), np.log1p(s3), np.log1p(s12), (s12 > 0).astype(float), depuis,
                            0.5 ** (depuis / 6), np.log1p(N[:, t]), np.log1p(n3),
                            np.log1p(s3 / 3) - np.log1p(s12 / 12)])


def entrainer() -> int:
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    morts, _, voisins = lire(("historique",))
    pays = sorted({p for p, _ in morts})
    debut, fin = mi("1989-01"), mi("2025-12")
    D, N = matrices(morts, pays, voisins, debut, fin)
    X = np.vstack([variables(D, N, t) for t in range(D.shape[1] - 1)])
    y = np.concatenate([(D[:, t + 1] >= SEUIL).astype(int) for t in range(D.shape[1] - 1)])
    st = np.concatenate([[etat(v) for v in D[:, t]] for t in range(D.shape[1] - 1)])
    sc = StandardScaler().fit(X)
    lr = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(X), y)
    matrice = {str(s_): float(y[st == s_].mean()) for s_ in range(4) if (st == s_).any()}
    DOSSIER.mkdir(parents=True, exist_ok=True)
    MODELE.write_text(json.dumps({
        "appris_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "periode": ["1989-01", "2025-12"],
        "source": "UCDP GED historique (définitif)", "seuil_morts": SEUIL, "variables": VARIABLES,
        "moyenne": sc.mean_.tolist(), "echelle": sc.scale_.tolist(), "coef": lr.coef_[0].tolist(),
        "constante": float(lr.intercept_[0]), "matrice_enchainements": matrice, "lignes": int(len(y))},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"appris sur {len(y)} pays-mois ; matrice {matrice}")
    return 0


def probas(X: np.ndarray, m: dict) -> np.ndarray:
    z = ((X - np.array(m["moyenne"])) / np.array(m["echelle"])) @ np.array(m["coef"]) + m["constante"]
    return 1 / (1 + np.exp(-z))


def prevoir() -> int:
    m = json.loads(MODELE.read_text(encoding="utf-8"))
    morts, noms, voisins = lire(("historique", "cumul_annee", "mois"))
    pays = sorted({p for p, _ in morts})
    dernier = max(mo for _, mo in morts)
    deja = {json.loads(l)["mois_info"] for l in JOURNAL.open(encoding="utf-8")} if JOURNAL.exists() else set()
    if im(dernier) in deja:
        print(f"prévision depuis {im(dernier)} déjà faite")
        return 0
    debut = dernier - 24
    D, N = matrices(morts, pays, voisins, debut, dernier)
    X = variables(D, N, D.shape[1] - 1)
    p = probas(X, m)
    mat = m["matrice_enchainements"]
    ligne = {"fait_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "mois_info": im(dernier),
             "mois_cible": im(dernier + 1), "seuil_morts": SEUIL,
             "pays": {c: {"p": round(float(pi), 4), "morts_mois_info": float(D[i, -1]),
                          "p_matrice": round(mat.get(str(etat(D[i, -1])), 0.0), 4),
                          "persistance": float(D[i, -1] >= SEUIL)}
                      for i, (c, pi) in enumerate(zip(pays, p))}}
    DOSSIER.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    CARTE.write_text(json.dumps({
        "titre": f"Risque d'au moins {SEUIL} morts (UCDP) en {im(dernier + 1)}",
        "mois_info": im(dernier), "mois_cible": im(dernier + 1), "modele": "régression logistique (variables ViEWS)",
        "pays": [{"iso3": c, "nom": noms.get(c, c), "p": v["p"], "morts_mois_info": v["morts_mois_info"]}
                 for c, v in sorted(ligne["pays"].items(), key=lambda kv: -kv[1]["p"])]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    top = sorted(ligne["pays"].items(), key=lambda kv: -kv[1]["p"])[:10]
    print(f"prévision {im(dernier)} → {im(dernier + 1)} : " + ", ".join(f"{c} {v['p']:.2f}" for c, v in top))
    return 0


def noter() -> int:
    if not JOURNAL.exists():
        print("aucune prévision"); return 0
    morts, _, _ = lire(("historique", "cumul_annee", "mois"))
    dernier = max(mo for _, mo in morts)
    res, tous = [], {"brique": [], "matrice": [], "persistance": []}
    for l in JOURNAL.open(encoding="utf-8"):
        o = json.loads(l)
        cible = mi(o["mois_cible"])
        if cible > dernier:
            continue
        y = {c: float(morts.get((c, cible), 0.0) >= SEUIL) for c in o["pays"]}
        b = {k: [] for k in tous}
        for c, v in o["pays"].items():
            for k, cle in (("brique", "p"), ("matrice", "p_matrice"), ("persistance", "persistance")):
                e = (v[cle] - y[c]) ** 2
                b[k].append(e); tous[k].append(e)
        res.append({"mois_cible": o["mois_cible"], "pays": len(y), "positifs": int(sum(y.values())),
                    **{f"brier_{k}": round(sum(v) / len(v), 5) for k, v in b.items()}})
    SCORES.write_text(json.dumps({"note_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                  "dernier_mois_publie": im(dernier), "par_mois": res,
                                  "cumul": {k: round(sum(v) / len(v), 5) if v else None for k, v in tous.items()},
                                  "n": len(tous["brique"]),
                                  "note": "mois visés notés sur les événements candidats UCDP (révisables)"},
                                 ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res[-3:], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit({"entrainer": entrainer, "prevoir": prevoir, "noter": noter}[sys.argv[1]]())
