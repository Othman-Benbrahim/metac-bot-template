"""Essai préenregistré marches-humeur (preenregistrements/marches-humeur.md, validé le 2026-12-11 à 7 h 24, précisions
techniques écrites avant toute donnée). Une seule passe : le résultat registre/marches-humeur.json n'est jamais réécrit.

    uv run python mise_au_point/marches_humeur.py

Données : registre/humeur-indices.csv, humeur-meteo.csv, humeur-japon-matchs.csv, humeur-japon-tirs.csv
(collecte_marches_humeur.py, sur le serveur).
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
REG = Path(os.environ.get("ALPHABET_REGISTRE", RACINE / "registre"))
GRAINE, TIRAGES, PERMUTATIONS = 20261211, 2000, 20000
SEUIL_PLUIE = 1.0
LAT = {"NASDAQCOM": 40.7, "SP500": 40.7, "NIKKEI225": 35.7}


# ------------------------------------------------------------------ données
def rendements(serie: str) -> dict[str, float]:
    """jour → logarithme du rapport de la clôture du jour à la clôture précédente."""
    pts = sorted((r["jour"], float(r["valeur"])) for r in csv.DictReader(open(REG / "humeur-indices.csv", encoding="utf-8"))
                 if r["serie"] == serie and float(r["valeur"]) > 0)
    return {pts[i][0]: math.log(pts[i][1] / pts[i - 1][1]) for i in range(1, len(pts))}


def pluie(point: str) -> dict[str, float]:
    return {r["jour"]: float(r["pluie_mm"]) for r in csv.DictReader(open(REG / "humeur-meteo.csv", encoding="utf-8"))
            if r["point"] == point}


# ------------------------------------------------------------------ outils
def mois(j: str) -> str:
    return j[:7]


def boot_diff(R: dict[str, float], groupe: set[str], temoin: set[str]) -> np.ndarray:
    """Tirages par blocs mensuels de (moyenne du groupe − moyenne du témoin)."""
    par = defaultdict(lambda: [0.0, 0, 0.0, 0])
    for j, r in R.items():
        if j in groupe:
            par[mois(j)][0] += r
            par[mois(j)][1] += 1
        elif j in temoin:
            par[mois(j)][2] += r
            par[mois(j)][3] += 1
    M = sorted(par)
    A = np.array([par[m] for m in M])
    rng = np.random.default_rng(GRAINE)
    tir = np.empty(TIRAGES)
    for t in range(TIRAGES):
        s = A[rng.integers(0, len(M), len(M))].sum(axis=0)
        tir[t] = s[0] / max(s[1], 1) - s[2] / max(s[3], 1)
    return tir


def p_unilateral(tir: np.ndarray, signe: int) -> float:
    """Part des tirages du mauvais côté de zéro (attendu négatif : tirages ≥ 0 ; positif : ≤ 0)."""
    return float(np.mean(tir >= 0)) if signe < 0 else float(np.mean(tir <= 0))


def holm(ps: dict[str, float]) -> dict[str, float]:
    ordre = sorted(ps, key=ps.get)
    m, out, cumul = len(ordre), {}, 0.0
    for k, b in enumerate(ordre):
        cumul = max(cumul, min(1.0, (m - k) * ps[b]))
        out[b] = round(cumul, 4)
    return out


# ------------------------------------------------------------------ M1, M2 : pluie
def essai_pluie(serie: str, point: str, debut: str) -> dict:
    R = {j: r for j, r in rendements(serie).items() if j >= debut}
    P = pluie(point)
    R = {j: r for j, r in R.items() if j in P}
    g = {j for j in R if P[j] >= SEUIL_PLUIE}
    t = set(R) - g
    d = float(np.mean([R[j] for j in g]) - np.mean([R[j] for j in t]))
    tir = boot_diff(R, g, t)
    return {"effet": d, "ic": [float(x) for x in np.percentile(tir, [2.5, 97.5])], "p": p_unilateral(tir, -1),
            "jours_pluie": len(g), "jours_secs": len(t), "periode": [min(R), max(R)]}


# ------------------------------------------------------------------ M3 : changement d'heure
def dimanche(a: int, m: int, rang: int) -> date:
    """rang-ième dimanche du mois (rang = -1 : dernier)."""
    if rang > 0:
        d = date(a, m, 1)
        d += timedelta(days=(6 - d.weekday()) % 7)
        return d + timedelta(weeks=rang - 1)
    d = date(a + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - 6) % 7)


def changements_heure(a: int) -> list[date]:
    if a <= 2006:
        return [dimanche(a, 4, 1), dimanche(a, 10, -1)]
    return [dimanche(a, 3, 2), dimanche(a, 11, 1)]


def essai_heure(serie: str, debut: str) -> dict:
    R = {j: r for j, r in rendements(serie).items() if j >= debut}
    jours = sorted(R)
    g = set()
    for a in range(int(debut[:4]), int(jours[-1][:4]) + 1):
        for d in changements_heure(a):
            suivant = next((j for j in jours if j > d.isoformat()), None)
            if suivant:
                g.add(suivant)
    lundis = {j for j in R if date.fromisoformat(j).weekday() == 0}
    t = lundis - g
    d = float(np.mean([R[j] for j in g]) - np.mean([R[j] for j in t]))
    tir = boot_diff(R, g, t)
    return {"effet": d, "ic": [float(x) for x in np.percentile(tir, [2.5, 97.5])], "p": p_unilateral(tir, -1),
            "jours": len(g), "autres_lundis": len(t), "periode": [min(R), max(R)]}


# ------------------------------------------------------------------ M4 : nuits longues
def nuit(j: str, lat: float) -> float:
    d = date.fromisoformat(j)
    n = d.timetuple().tm_yday
    decl = math.radians(23.44) * math.sin(2 * math.pi * (284 + n) / 365)
    x = -math.tan(math.radians(lat)) * math.tan(decl)
    jour = 2 * math.degrees(math.acos(max(-1.0, min(1.0, x)))) / 15
    return 24 - jour


def automne_hiver(j: str) -> bool:
    md = j[5:]
    return md >= "09-21" or md <= "03-20"


def automne(j: str) -> bool:
    return "09-21" <= j[5:] <= "12-20"


def ols(R: dict[str, float], lat: float, jours: list[str]) -> np.ndarray:
    X = np.array([[1.0, (nuit(j, lat) - 12) if automne_hiver(j) else 0.0, 1.0 if automne(j) else 0.0] for j in jours])
    y = np.array([R[j] for j in jours])
    return np.linalg.lstsq(X, y, rcond=None)[0]


def essai_nuits(serie: str, debut: str) -> dict:
    R = {j: r for j, r in rendements(serie).items() if j >= debut}
    jours = sorted(R)
    b = ols(R, LAT[serie], jours)
    par = defaultdict(list)
    for j in jours:
        par[mois(j)].append(j)
    M = sorted(par)
    rng = np.random.default_rng(GRAINE)
    tir = np.empty((TIRAGES, 3))
    for t in range(TIRAGES):
        idx = rng.integers(0, len(M), len(M))
        js = [j for i in idx for j in par[M[i]]]
        tir[t] = ols(R, LAT[serie], js)
    return {"sad": float(b[1]), "ic_sad": [float(x) for x in np.percentile(tir[:, 1], [2.5, 97.5])],
            "p": p_unilateral(tir[:, 1], +1), "automne": float(b[2]),
            "ic_automne": [float(x) for x in np.percentile(tir[:, 2], [2.5, 97.5])], "jours": len(jours),
            "periode": [jours[0], jours[-1]]}


# ------------------------------------------------------------------ M5 : éliminations du Japon
TOURNOIS = {"FIFA World Cup", "AFC Asian Cup"}


def eliminations(debut: str) -> list[dict]:
    M = [r for r in csv.DictReader(open(REG / "humeur-japon-matchs.csv", encoding="utf-8"))
         if r["tournament"] in TOURNOIS and r["date"] >= debut]
    T = {(r["date"], r["home_team"], r["away_team"]): r["winner"]
         for r in csv.DictReader(open(REG / "humeur-japon-tirs.csv", encoding="utf-8"))}
    out = []
    for r in M:
        j = r["home_team"] == "Japan"
        try:
            pj, pa = (int(r["home_score"]), int(r["away_score"])) if j else (int(r["away_score"]), int(r["home_score"]))
        except ValueError:
            continue
        gagnant_tirs = T.get((r["date"], r["home_team"], r["away_team"]))
        perdu = pj < pa or (pj == pa and gagnant_tirs not in (None, "", "Japan"))
        # dernier match du Japon dans ce tournoi (même compétition, 60 jours)
        fin = (date.fromisoformat(r["date"]) + timedelta(days=60)).isoformat()
        dernier = not any(x["tournament"] == r["tournament"] and r["date"] < x["date"] <= fin for x in M)
        # élimination directe : un nul n'élimine qu'aux tirs au but ; une défaite en poule n'est pas un match à
        # élimination directe → on garde les défaites suivies d'aucun match ET au moins 3 matchs du Japon avant dans
        # le tournoi (phase finale passée les poules), ou une défaite aux tirs au but
        avant = [x for x in M if x["tournament"] == r["tournament"] and
                 (date.fromisoformat(r["date"]) - timedelta(days=45)).isoformat() <= x["date"] < r["date"]]
        ko = gagnant_tirs is not None or len(avant) >= 3
        if perdu and dernier and ko:
            out.append({"date": r["date"], "adversaire": r["away_team"] if j else r["home_team"], "tournoi": r["tournament"],
                        "score": f"{pj}-{pa}" + (" (tirs au but)" if gagnant_tirs else "")})
    return out


def essai_japon(debut: str) -> dict:
    R = {j: r for j, r in rendements("NIKKEI225").items() if j >= debut}
    jours = sorted(R)
    E = eliminations(debut)
    lendemains = []
    for e in E:
        s = next((j for j in jours if j > e["date"]), None)
        if s:
            e["jour_bourse"] = s
            e["rendement"] = R[s]
            lendemains.append(R[s])
    moy = float(np.mean(lendemains)) if lendemains else float("nan")
    base = float(np.mean(list(R.values())))
    rng = np.random.default_rng(GRAINE)
    v = np.array([R[j] for j in jours])
    k = len(lendemains)
    perm = np.array([v[rng.integers(0, len(v), k)].mean() for _ in range(PERMUTATIONS)]) if k else np.array([0.0])
    p = float(np.mean(perm <= moy)) if k else 1.0
    return {"effet": moy - base, "moyenne_lendemains": moy, "moyenne_tous_jours": base, "p": p, "evenements": E,
            "periode": [jours[0], jours[-1]]}


def calculer() -> dict:
    E = {"M1_pluie_new_york_nasdaq": essai_pluie("NASDAQCOM", "new_york", "2004-01-01"),
         "M2_pluie_tokyo_nikkei": essai_pluie("NIKKEI225", "tokyo", "2004-01-01"),
         "M3_changement_heure_nasdaq": essai_heure("NASDAQCOM", "2001-01-01"),
         "M4_nuits_nasdaq": essai_nuits("NASDAQCOM", "2004-01-01"),
         "M4_nuits_nikkei": essai_nuits("NIKKEI225", "2004-01-01"),
         "M5_eliminations_japon_nikkei": essai_japon("2008-01-01")}
    H = holm({k: v["p"] for k, v in E.items()})
    for k, v in E.items():
        v["p_holm"] = H[k]
        attendu_neg = not k.startswith("M4")
        sens = (v["effet"] < 0) if attendu_neg else (v["sad"] > 0)
        v["tient"] = bool(sens and H[k] < 0.05)
    montres = {"M1_pluie_new_york_sp500_2016": essai_pluie("SP500", "new_york", "2016-01-01"),
               "M3_changement_heure_sp500_2016": essai_heure("SP500", "2016-01-01"),
               "M4_nuits_sp500_2016": essai_nuits("SP500", "2016-01-01")}
    return {"preenregistrement": "preenregistrements/marches-humeur.md", "au_critere": E,
            "montres_non_comptes": montres}


def ecrire(R: dict) -> None:
    f = REG / "marches-humeur.json"
    if f.exists():
        raise SystemExit("registre/marches-humeur.json existe déjà : une seule passe (préenregistrement).")
    f.write_text(json.dumps(R, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    from datetime import datetime, timezone
    R = calculer()
    R["calcule"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    ecrire(R)
    print(json.dumps({k: {x: v[x] for x in v if x != "evenements"} for k, v in R["au_critere"].items()}, ensure_ascii=False, indent=1))
