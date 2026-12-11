"""Essai préenregistré marches-bots (preenregistrements/marches-bots.md, validé le 2026-12-11 à 9 h 21 ; précisions
techniques écrites avant toute donnée). Une seule passe : registre/marches-bots.json n'est jamais réécrit.

    uv run python mise_au_point/marches_bots.py
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from mise_au_point import marches_largeur as ml  # noqa: E402

REG = Path(os.environ.get("ALPHABET_REGISTRE", RACINE / "registre"))
GRAINE, TIRAGES = 20261211, 2000
CIBLE = 0.10
PERIODES = {"NASDAQCOM": ("2004-01-01", "2016-01-01"), "NIKKEI225": ("2004-01-01", "2016-01-01"),
            "CBBTCUSD": ("2016-01-01", "2020-01-01"), "CBETHUSD": ("2016-01-01", "2020-01-01")}   # (début réglage, début épreuve)
JOURS_AN = {"NASDAQCOM": 252, "NIKKEI225": 252, "CBBTCUSD": 365, "CBETHUSD": 365}
FINANCEMENT = {"CBBTCUSD": "BTCUSDT", "CBETHUSD": "ETHUSDT"}


# ------------------------------------------------------------------ données
def cours(serie: str) -> tuple[list[str], np.ndarray]:
    f = REG / ("humeur-indices.csv" if serie in ("NASDAQCOM", "NIKKEI225") else "fred.csv")
    pts = sorted((r["jour"], float(r["valeur"])) for r in csv.DictReader(open(f, encoding="utf-8"))
                 if r["serie"] == serie and r["valeur"] not in ("", ".") and float(r["valeur"]) > 0)
    return [j for j, _ in pts], np.array([v for _, v in pts])


def taux() -> dict[str, float]:
    return {r["jour"]: float(r["dgs10"]) for r in csv.DictReader(open(REG / "bots-taux.csv", encoding="utf-8"))}


def financement(produit: str) -> dict[str, float]:
    f = REG / "bots-financement.csv"
    if not f.exists():
        return {}
    return {r["jour"]: float(r["financement"]) for r in csv.DictReader(open(f, encoding="utf-8")) if r["produit"] == produit}


# ------------------------------------------------------------------ signaux des familles
class Serie:
    def __init__(self, nom: str):
        self.nom, self.N = nom, JOURS_AN[nom]
        self.jours, self.P = cours(nom)
        lp = np.log(self.P)
        n = len(lp)
        self.r = np.full(n, np.nan)
        self.r[1:] = np.diff(lp)
        nan = lambda: np.full(n, np.nan)   # noqa: E731
        self.v20, self.v60, self.f1, self.f2, self.vente, self.fr, self.fv = (nan() for _ in range(7))
        pos, ex = nan(), nan()
        for i in range(253, n):
            self.v20[i] = np.std(self.r[i - 19:i + 1], ddof=1) * math.sqrt(self.N)
            self.v60[i] = np.std(self.r[i - 59:i + 1], ddof=1) * math.sqrt(self.N)
            s = np.mean([np.sign(lp[i] - lp[i - k]) for k in (21, 63, 252)])
            pos[i] = max(-2.0, min(2.0, s * CIBLE / self.v60[i]))
            ex[i] = min(2.0, CIBLE / self.v20[i])
            if not np.isnan(pos[i - 1]):
                self.f1[i] = pos[i] - pos[i - 1]
                self.f2[i] = ex[i] / ex[i - 1] - 1
                self.vente[i] = max(0.0, -self.f2[i])
            if i + 5 < n:
                self.fr[i] = float(np.sum(self.r[i + 1:i + 6]))
                self.fv[i] = math.log(max(1e-6, np.std(self.r[i + 1:i + 6], ddof=1) * math.sqrt(self.N)))
        self.lv = np.log(self.v20)
        F = financement(FINANCEMENT.get(nom, ""))
        self.fin = np.array([F.get(j, np.nan) for j in self.jours])

    def masque(self, periode: str) -> np.ndarray:
        d, e = PERIODES[self.nom]
        return np.array([(d <= j < e) if periode == "reglage" else (j >= e) for j in self.jours])


def rebalancement(s: Serie) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
    """Famille 3 (NASDAQ) : pour chaque mois, D au 6e jour avant la fin, rendement des 5 derniers jours, indice du jour."""
    T = taux()
    yv, dern = [], None
    for j in s.jours:
        dern = T.get(j, dern)
        yv.append(dern)
    br = np.zeros(len(s.jours))
    for i in range(1, len(s.jours)):
        if yv[i] is not None and yv[i - 1] is not None:
            br[i] = -8 * (yv[i] - yv[i - 1]) / 100 + yv[i - 1] / 100 / 252
    par_mois = defaultdict(list)
    for i, j in enumerate(s.jours):
        par_mois[j[:7]].append(i)
    mois = sorted(par_mois)
    D, Y, I, M = [], [], [], []
    for a, b in zip(mois, mois[1:]):
        idx = par_mois[b]
        if len(idx) < 11:
            continue
        debut, i6, fin = par_mois[a][-1], idx[-6], idx[-1]
        req = math.log(s.P[i6] / s.P[debut])
        rb = float(np.sum(br[debut + 1:i6 + 1]))
        D.append(req - rb)
        Y.append(math.log(s.P[fin] / s.P[i6]))
        I.append(i6)
        M.append(b)
    return np.array(D), np.array(Y), np.array(I), M


# ------------------------------------------------------------------ régressions et tirages
def coef(X: np.ndarray, y: np.ndarray, k: int) -> float:
    return float(np.linalg.lstsq(X, y, rcond=None)[0][k])


def test_pente(X: np.ndarray, y: np.ndarray, mois: list[str], k: int, signe: int) -> dict:
    ok = ~np.isnan(X).any(axis=1) & ~np.isnan(y)
    X, y = X[ok], y[ok]
    mois = [m for m, o in zip(mois, ok) if o]
    b = coef(X, y, k)
    par = defaultdict(list)
    for t, m in enumerate(mois):
        par[m].append(t)
    M = sorted(par)
    rng = np.random.default_rng(GRAINE)
    tir = np.empty(TIRAGES)
    for t in range(TIRAGES):
        idx = np.concatenate([par[M[u]] for u in rng.integers(0, len(M), len(M))])
        tir[t] = coef(X[idx], y[idx], k)
    p = float(np.mean(tir <= 0)) if signe > 0 else float(np.mean(tir >= 0))
    return {"pente": b, "ic": [float(x) for x in np.percentile(tir, [2.5, 97.5])], "p": p, "n": int(len(y)),
            "sens_attendu": "positif" if signe > 0 else "negatif"}


def partie_a(S: dict[str, Serie]) -> dict:
    T = {}
    for nom, s in S.items():
        m = s.masque("epreuve")
        mois = [j[:7] for j, o in zip(s.jours, m) if o]
        un = np.ones(m.sum())
        T[f"A1_tendance_{nom}"] = test_pente(np.column_stack([un, s.f1[m]]), s.fr[m], mois, 1, +1)
        T[f"A2_cible_vol_{nom}"] = test_pente(np.column_stack([un, s.f2[m]]), s.fr[m], mois, 1, +1)
        T[f"A3_ventes_forcees_agitation_{nom}"] = test_pente(np.column_stack([un, s.lv[m], s.vente[m]]), s.fv[m], mois, 2, +1)
        if nom in FINANCEMENT:
            T[f"A5_financement_{nom}"] = test_pente(np.column_stack([un, s.fin[m]]), s.fr[m], mois, 1, -1)
            T[f"A6_financement_agitation_{nom}"] = test_pente(np.column_stack([un, s.lv[m], s.fin[m]]), s.fv[m], mois, 2, +1)
    s = S["NASDAQCOM"]
    D, Y, I, M = rebalancement(s)
    e = PERIODES["NASDAQCOM"][1]
    ok = np.array([m + "-01" >= e for m in M])
    T["A4_reequilibrage_NASDAQCOM"] = test_pente(np.column_stack([np.ones(ok.sum()), D[ok]]), Y[ok],
                                                 [m for m, o in zip(M, ok) if o], 1, -1)
    if any(np.isnan(S[n].fin[S[n].masque("epreuve")]).all() for n in FINANCEMENT):
        for k in [k for k in T if k.startswith(("A5", "A6"))]:
            T[k]["retire"] = "pas de taux de financement"
    H = ml.holm({k: v["p"] for k, v in T.items() if "retire" not in v})
    for k, v in T.items():
        v["p_holm"] = H.get(k)
        bon_sens = v["pente"] > 0 if v["sens_attendu"] == "positif" else v["pente"] < 0
        v["tient"] = bool("retire" not in v and bon_sens and H[k] < 0.05)
    return T


# ------------------------------------------------------------------ partie B : la foule
def zscore(x: np.ndarray, ref: np.ndarray) -> np.ndarray:
    mu, sd = np.nanmean(ref), np.nanstd(ref)
    return (x - mu) / (sd if sd > 0 else 1.0)


def foule(s: Serie) -> tuple[np.ndarray, np.ndarray]:
    """Dérive prévue des 5 jours et multiplicateur de volatilité, poids réglés sur la période de réglage."""
    R = s.masque("reglage")
    cols = [zscore(s.f1, s.f1[R]), zscore(s.f2, s.f2[R])]
    if s.nom in FINANCEMENT and not np.isnan(s.fin[R]).all():
        cols.append(zscore(s.fin, s.fin[R]))
    if s.nom == "NASDAQCOM":
        D, _, I, _ = rebalancement(s)
        x3 = np.zeros(len(s.jours))
        x3[I] = D
        cols.append(zscore(x3, x3[R & (x3 != 0)]) * (x3 != 0))
    X = np.column_stack([np.ones(len(s.jours))] + cols)
    ok = R & ~np.isnan(X).any(axis=1) & ~np.isnan(s.fr)
    b = np.linalg.lstsq(X[ok], s.fr[ok], rcond=None)[0]
    derive = X @ b - b[0]                                  # écart à la moyenne de réglage : pas de dérive de fond
    vcols = [s.vente] + ([s.fin] if len(cols) > 2 and s.nom in FINANCEMENT else [])
    V = np.column_stack([np.ones(len(s.jours)), s.lv] + vcols)
    okv = R & ~np.isnan(V).any(axis=1) & ~np.isnan(s.fv)
    c = np.linalg.lstsq(V[okv], s.fv[okv], rcond=None)[0]
    moy = np.array([np.nanmean(v[okv]) for v in vcols])
    mult = np.exp(np.column_stack(vcols) @ c[2:] - moy @ c[2:])
    return np.nan_to_num(derive), np.nan_to_num(mult, nan=1.0)


def prob_derive(forme: str, x: float, m: float, s: float, cdf) -> float:
    """« à la date » : (x − m) / s ; « atteint avant » : réflexion sur la distance au seuil diminuée de la dérive."""
    if forme == "date":
        u = float(cdf((x - m) / s))
        return 1 - u if x > 0 else u
    d = abs(x - m) if (x - m) * x > 0 else 0.0
    return min(1.0, 2 * (1 - float(cdf(d / s))))


def partie_b(S: dict[str, Serie]) -> dict:
    Q = []
    for nom, s in S.items():
        derive, mult = foule(s)
        jours, P, N = s.jours, s.P, s.N
        debut_r, debut_e = PERIODES[nom]
        nu = {}
        for h in ml.HORIZONS:
            z = []
            for i in range(300, len(jours), ml.PAS_DEPART):
                if not (debut_r <= jours[i] < debut_e):
                    continue
                o = ml.issues(jours, P, i, h)
                if not o or o["fin"] >= debut_e:
                    continue
                s0 = np.std(s.r[i - 29:i + 1], ddof=1) * math.sqrt(N) * math.sqrt(h / 365)
                z.append(math.log(o["s_fin"] / P[i]) / s0)
            nu[h] = ml.nu_ajuster(np.array(z))
        for i in range(300, len(jours), ml.PAS_DEPART):
            if jours[i] < debut_e:
                continue
            for h in ml.HORIZONS:
                o = ml.issues(jours, P, i, h)
                if not o:
                    continue
                s0 = float(np.std(s.r[i - 29:i + 1], ddof=1) * math.sqrt(N) * math.sqrt(h / 365))
                cdf = (lambda v, n=nu[h]: ml.t_unitaire_cdf(v, n))
                for sgn in (1, -1):
                    for ec in ml.ECARTS:
                        k = P[i] * (1 + sgn * ec)
                        x = math.log(k / P[i])
                        for forme in ("date", "touche"):
                            if forme == "date":
                                y = int(o["s_fin"] > k) if sgn > 0 else int(o["s_fin"] < k)
                            else:
                                y = int(o["max"] >= k) if sgn > 0 else int(o["min"] <= k)
                            pr = prob_derive(forme, x, 0.0, s0, cdf)
                            pf = prob_derive(forme, x, float(derive[i]), s0 * float(mult[i]), cdf)
                            Q.append((jours[i][:7], ml.perte(pf, y) - ml.perte(pr, y), ml.perte(pr, y)))
    par = defaultdict(lambda: [0.0, 0])
    for m, d, _ in Q:
        par[m][0] += d
        par[m][1] += 1
    M = sorted(par)
    Sv, Cv = np.array([par[m][0] for m in M]), np.array([par[m][1] for m in M])
    rng = np.random.default_rng(GRAINE)
    tir = np.array([Sv[idx].sum() / Cv[idx].sum() for idx in (rng.integers(0, len(M), len(M)) for _ in range(TIRAGES))])
    delta = float(Sv.sum() / Cv.sum())
    ic = [float(x) for x in np.percentile(tir, [2.5, 97.5])]
    return {"questions": len(Q), "perte_reference": float(np.mean([q[2] for q in Q])), "delta_foule": delta, "ic": ic,
            "p": float(np.mean(tir >= 0)), "tient": bool(delta < 0 and ic[1] < 0)}


def calculer() -> dict:
    S = {n: Serie(n) for n in PERIODES}
    return {"preenregistrement": "preenregistrements/marches-bots.md", "partie_a": partie_a(S), "partie_b": partie_b(S)}


def ecrire(R: dict) -> None:
    f = REG / "marches-bots.json"
    if f.exists():
        raise SystemExit("registre/marches-bots.json existe déjà : une seule passe (préenregistrement).")
    f.write_text(json.dumps(R, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    from datetime import datetime, timezone
    R = calculer()
    R["calcule"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    ecrire(R)
    print(json.dumps(R, ensure_ascii=False, indent=1))
