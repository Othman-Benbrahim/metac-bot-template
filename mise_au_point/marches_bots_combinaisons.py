"""Essai préenregistré marches-bots-combinaisons (preenregistrements/marches-bots-combinaisons.md, validé le
2026-12-11 à 12 h 02 ; précisions techniques écrites avant tout calcul). Une seule passe.

    uv run python mise_au_point/marches_bots_combinaisons.py
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from mise_au_point import marches_bots as mb  # noqa: E402
from mise_au_point import marches_largeur as ml  # noqa: E402

GRAINE, TIRAGES = 20261211, 2000
PERIODES = {  # (début réglage, début sélection, début épreuve)
    "NASDAQCOM": ("2004-01-01", "2012-01-01", "2016-01-01"),
    "NIKKEI225": ("2004-01-01", "2012-01-01", "2016-01-01"),
    "CBBTCUSD": ("2019-09-10", "2022-01-01", "2023-01-01"),
    "CBETHUSD": ("2019-09-10", "2022-01-01", "2023-01-01"),
}
FENETRES_TENDANCE = {"t21": (21,), "t63": (63,), "t252": (252,), "tmix": (21, 63, 252)}
FENETRES_VOL = (20, 60)


# ------------------------------------------------------------------ variables
def variables(s: mb.Serie) -> dict[str, np.ndarray]:
    lp, r, n = np.log(s.P), s.r, len(s.jours)
    sig = {L: np.full(n, np.nan) for L in (20, 60)}
    for i in range(253, n):
        for L in (20, 60):
            sig[L][i] = np.std(r[i - L + 1:i + 1], ddof=1) * math.sqrt(s.N)
    V: dict[str, np.ndarray] = {}
    for nom, ks in FENETRES_TENDANCE.items():
        pos = np.full(n, np.nan)
        for i in range(253, n):
            pos[i] = max(-2.0, min(2.0, np.mean([np.sign(lp[i] - lp[i - k]) for k in ks]) * mb.CIBLE / sig[60][i]))
        f = np.full(n, np.nan)
        f[1:] = pos[1:] - pos[:-1]
        V[f"tendance_{nom}"] = f
    for L in FENETRES_VOL:
        e = np.minimum(2.0, mb.CIBLE / sig[L])
        f = np.full(n, np.nan)
        f[1:] = e[1:] / e[:-1] - 1
        V[f"cible_vol_{L}"] = f
        V[f"ventes_forcees_{L}"] = np.where(np.isnan(f), np.nan, np.maximum(0.0, -f))
    if s.nom == "NASDAQCOM":
        D, _, I, _ = mb.rebalancement(s)
        x3 = np.zeros(n)
        x3[I] = D
        V["reequilibrage"] = x3
    if s.nom in mb.FINANCEMENT:
        V["financement"] = s.fin
    return V


def combinaisons(nom: str) -> list[tuple[tuple[str, ...], tuple[str, ...]]]:
    """(variables de direction, variables d'agitation) ; au plus une variante par famille de chaque côté."""
    fam_dir = [[None] + [f"tendance_{k}" for k in FENETRES_TENDANCE], [None] + [f"cible_vol_{L}" for L in FENETRES_VOL]]
    fam_agi = [[None] + [f"ventes_forcees_{L}" for L in FENETRES_VOL]]
    if nom == "NASDAQCOM":
        fam_dir.append([None, "reequilibrage"])
    if nom in mb.FINANCEMENT:
        fam_dir.append([None, "financement"])
        fam_agi.append([None, "financement"])
    out = []
    for d in itertools.product(*fam_dir):
        for a in itertools.product(*fam_agi):
            dd, aa = tuple(x for x in d if x), tuple(x for x in a if x)
            if dd or aa:
                out.append((dd, aa))
    return out


# ------------------------------------------------------------------ réglage d'une combinaison
def regler(s: mb.Serie, V: dict, combo, masque_fit: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = len(s.jours)
    dd, aa = combo
    derive, mult = np.zeros(n), np.ones(n)
    if dd:
        cols = []
        for v in dd:
            x = V[v]
            ref = x[masque_fit & (x != 0)] if v == "reequilibrage" else x[masque_fit]
            z = mb.zscore(x, ref)
            cols.append(z * (x != 0) if v == "reequilibrage" else z)
        X = np.column_stack([np.ones(n)] + cols)
        ok = masque_fit & ~np.isnan(X).any(axis=1) & ~np.isnan(s.fr)
        b = np.linalg.lstsq(X[ok], s.fr[ok], rcond=None)[0]
        derive = np.nan_to_num(X @ b - b[0])
    if aa:
        A = np.column_stack([V[v] for v in aa])
        X = np.column_stack([np.ones(n), s.lv, A])
        ok = masque_fit & ~np.isnan(X).any(axis=1) & ~np.isnan(s.fv)
        c = np.linalg.lstsq(X[ok], s.fv[ok], rcond=None)[0][2:]
        moy = np.nanmean(A[ok], axis=0)
        mult = np.nan_to_num(np.exp((A - moy) @ c), nan=1.0)
    return derive, mult


# ------------------------------------------------------------------ banc
def departs(s: mb.Serie, debut: str, fin: str | None, borne_echeance: str | None) -> list[tuple]:
    """(i, h, issue, écart-type quotidien) des départs dans [debut, fin[, échéance avant borne_echeance si donnée."""
    out = []
    for i in range(300, len(s.jours), ml.PAS_DEPART):
        j = s.jours[i]
        if j < debut or (fin and j >= fin):
            continue
        sd = float(np.std(s.r[i - 29:i + 1], ddof=1))
        for h in ml.HORIZONS:
            o = ml.issues(s.jours, s.P, i, h)
            if o and (borne_echeance is None or o["fin"] < borne_echeance):
                out.append((i, h, o, sd))
    return out


def ecarts(s: mb.Serie, D: list[tuple], nu: dict, derive: np.ndarray, mult: np.ndarray) -> list[tuple[str, float, float]]:
    out = []
    for i, h, o, sd in D:
        n = s.N * h / 365
        k = min(5.0, n)
        s_ref = sd * math.sqrt(n)
        s_c = sd * math.sqrt(k * mult[i] ** 2 + (n - k))
        cdf = (lambda v, nn=nu[h]: ml.t_unitaire_cdf(v, nn))
        for sgn in (1, -1):
            for ec in ml.ECARTS:
                K = s.P[i] * (1 + sgn * ec)
                x = math.log(K / s.P[i])
                for forme in ("date", "touche"):
                    if forme == "date":
                        y = int(o["s_fin"] > K) if sgn > 0 else int(o["s_fin"] < K)
                    else:
                        y = int(o["max"] >= K) if sgn > 0 else int(o["min"] <= K)
                    pr = mb.prob_derive(forme, x, 0.0, s_ref, cdf)
                    pc = mb.prob_derive(forme, x, float(derive[i]), s_c, cdf)
                    out.append((s.jours[i], ml.perte(pc, y) - ml.perte(pr, y), ml.perte(pr, y)))
    return out


def tirer(E: list[tuple]) -> dict:
    par = defaultdict(lambda: [0.0, 0])
    for j, d, _ in E:
        par[j[:7]][0] += d
        par[j[:7]][1] += 1
    M = sorted(par)
    S, C = np.array([par[m][0] for m in M]), np.array([par[m][1] for m in M])
    rng = np.random.default_rng(GRAINE)
    tir = np.array([S[ix].sum() / C[ix].sum() for ix in (rng.integers(0, len(M), len(M)) for _ in range(TIRAGES))])
    d = float(S.sum() / C.sum())
    return {"questions": len(E), "perte_reference": float(np.mean([e[2] for e in E])), "delta": d,
            "ic": [float(v) for v in np.percentile(tir, [2.5, 97.5])], "p": float(np.mean(tir >= 0))}


def categorie(nom: str) -> dict:
    s = mb.Serie(nom)
    V = variables(s)
    r0, s0, e0 = PERIODES[nom]
    j = s.jours
    fit = np.array([(r0 <= j[i] < s0) and (i + 5 < len(j) and j[i + 5] < s0) for i in range(len(j))])
    # degrés de liberté par horizon, réglés sur la période de réglage
    nu = {}
    for h in ml.HORIZONS:
        z = [math.log(o["s_fin"] / s.P[i]) / (sd * math.sqrt(s.N * h / 365))
             for i, hh, o, sd in departs(s, r0, s0, s0) if hh == h]
        nu[h] = ml.nu_ajuster(np.array(z))
    D_sel, D_ep = departs(s, s0, e0, e0), departs(s, e0, None, None)
    classement = []
    for combo in combinaisons(nom):
        derive, mult = regler(s, V, combo, fit)
        E = ecarts(s, D_sel, nu, derive, mult)
        classement.append({"direction": list(combo[0]), "agitation": list(combo[1]),
                           "delta_selection": float(np.mean([e[1] for e in E]))})
    classement.sort(key=lambda c: c["delta_selection"])
    choix = classement[0]
    derive, mult = regler(s, V, (tuple(choix["direction"]), tuple(choix["agitation"])), fit)
    E = ecarts(s, D_ep, nu, derive, mult)
    par_an = defaultdict(list)
    for jj, d, _ in E:
        par_an[jj[:4]].append(d)
    seules = [c for c in classement if len(c["direction"]) + len(c["agitation"]) == 1]
    return {"combinaisons_essayees": len(classement), "retenue": choix, "epreuve": tirer(E),
            "epreuve_par_annee_montre": {a: float(np.mean(v)) for a, v in sorted(par_an.items())},
            "classement_selection_10_premieres_montre": classement[:10],
            "familles_seules_selection_montre": seules, "questions_selection": len(D_sel) * 16,
            "nu": {str(h): v for h, v in nu.items()}}


def calculer() -> dict:
    C = {nom: categorie(nom) for nom in PERIODES}
    H = ml.holm({k: v["epreuve"]["p"] for k, v in C.items()})
    for k, v in C.items():
        e = v["epreuve"]
        v["p_holm"] = H[k]
        v["gagne"] = bool(e["delta"] < 0 and e["ic"][1] < 0 and H[k] < 0.05)
    return {"preenregistrement": "preenregistrements/marches-bots-combinaisons.md", "categories": C}


def ecrire(R: dict) -> None:
    f = mb.REG / "marches-bots-combinaisons.json"
    if f.exists():
        raise SystemExit("registre/marches-bots-combinaisons.json existe déjà : une seule passe (préenregistrement).")
    f.write_text(json.dumps(R, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    from datetime import datetime, timezone
    R = calculer()
    R["calcule"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    ecrire(R)
    for k, v in R["categories"].items():
        print(k, v["combinaisons_essayees"], v["retenue"], v["epreuve"], v["p_holm"], v["gagne"])
