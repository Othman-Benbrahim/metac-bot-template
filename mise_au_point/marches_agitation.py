"""Essai préenregistré marches-agitation (preenregistrements/marches-agitation.md, validé le 2026-12-11 à 9 h 33).

    uv run python mise_au_point/marches_agitation.py epreuve        # partie 1, une seule passe
    uv run python mise_au_point/marches_agitation.py confirmation   # partie 2, le 2027-03-31 ou après

Réutilise mise_au_point/marches_bots.py (données, signaux, banc, loi de Student).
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

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from mise_au_point import marches_bots as mb  # noqa: E402
from mise_au_point import marches_largeur as ml  # noqa: E402

GRAINE, TIRAGES = 20261211, 2000
DEBUT_CONFIRMATION = "2026-12-12"
LECTURE_B = "2027-03-31"


def signal(s: mb.Serie) -> np.ndarray:
    return s.fin if s.nom in mb.FINANCEMENT else s.vente


def regler(s: mb.Serie) -> dict:
    """Coefficient c du signal dans log(agitation future) ~ 1 + log(agitation des 20 jours) + signal (réglage)."""
    R = s.masque("reglage")
    x = signal(s)
    V = np.column_stack([np.ones(len(s.jours)), s.lv, x])
    ok = R & ~np.isnan(V).any(axis=1) & ~np.isnan(s.fv)
    c = np.linalg.lstsq(V[ok], s.fv[ok], rcond=None)[0]
    nu = {}
    debut_r, debut_e = mb.PERIODES[s.nom]
    for h in ml.HORIZONS:
        z = []
        for i in range(300, len(s.jours), ml.PAS_DEPART):
            if not (debut_r <= s.jours[i] < debut_e):
                continue
            o = ml.issues(s.jours, s.P, i, h)
            if not o or o["fin"] >= debut_e:
                continue
            s0 = np.std(s.r[i - 29:i + 1], ddof=1) * math.sqrt(s.N * h / 365)
            z.append(math.log(o["s_fin"] / s.P[i]) / s0)
        nu[h] = ml.nu_ajuster(np.array(z))
    return {"c": float(c[2]), "moyenne_signal": float(np.nanmean(x[ok])), "nu": {str(h): v for h, v in nu.items()},
            "n_reglage": int(ok.sum())}


def questions(s: mb.Serie, P: dict, debut: str):
    x = signal(s)
    for i in range(300, len(s.jours), ml.PAS_DEPART):
        if s.jours[i] < debut or np.isnan(x[i]):
            continue
        sd = float(np.std(s.r[i - 29:i + 1], ddof=1))
        mult = math.exp(P["c"] * (x[i] - P["moyenne_signal"]))
        for h in ml.HORIZONS:
            o = ml.issues(s.jours, s.P, i, h)
            if not o:
                continue
            n = s.N * h / 365
            k = min(5.0, n)
            s_ref, s_ag = sd * math.sqrt(n), sd * math.sqrt(k * mult * mult + (n - k))
            nu = P["nu"][str(h)]
            cdf = (lambda v, nn=nu: ml.t_unitaire_cdf(v, nn))
            for sgn in (1, -1):
                for ec in ml.ECARTS:
                    K = s.P[i] * (1 + sgn * ec)
                    xx = math.log(K / s.P[i])
                    for forme in ("date", "touche"):
                        if forme == "date":
                            y = int(o["s_fin"] > K) if sgn > 0 else int(o["s_fin"] < K)
                        else:
                            y = int(o["max"] >= K) if sgn > 0 else int(o["min"] <= K)
                        pr = mb.prob_derive(forme, xx, 0.0, s_ref, cdf)
                        pa = mb.prob_derive(forme, xx, 0.0, s_ag, cdf)
                        yield s.jours[i][:7], ml.perte(pa, y) - ml.perte(pr, y), ml.perte(pr, y)


def juger(Q: list) -> dict:
    par = defaultdict(lambda: [0.0, 0])
    for m, d, _ in Q:
        par[m][0] += d
        par[m][1] += 1
    M = sorted(par)
    S, C = np.array([par[m][0] for m in M]), np.array([par[m][1] for m in M])
    rng = np.random.default_rng(GRAINE)
    tir = np.array([S[ix].sum() / C[ix].sum() for ix in (rng.integers(0, len(M), len(M)) for _ in range(TIRAGES))])
    d = float(S.sum() / C.sum())
    ic = [float(v) for v in np.percentile(tir, [2.5, 97.5])]
    return {"questions": len(Q), "perte_reference": float(np.mean([q[2] for q in Q])) if Q else None, "delta": d,
            "ic": ic, "gagne": bool(d < 0 and ic[1] < 0)}


def epreuve() -> dict:
    out, tout = {"preenregistrement": "preenregistrements/marches-agitation.md", "parametres_figes": {}, "par_actif": {}}, []
    for nom in mb.PERIODES:
        s = mb.Serie(nom)
        P = regler(s)
        out["parametres_figes"][nom] = P
        Q = list(questions(s, P, mb.PERIODES[nom][1]))
        out["par_actif"][nom] = {k: v for k, v in juger(Q).items()}
        tout += Q
    out["critere"] = juger(tout)
    return out


def confirmation() -> dict:
    from datetime import date
    if date.today().isoformat() < LECTURE_B:
        raise SystemExit(f"lecture de la partie 2 le {LECTURE_B} ou après (préenregistrement).")
    figes = json.loads((mb.REG / "marches-agitation.json").read_text(encoding="utf-8"))["parametres_figes"]
    tout, par = [], {}
    for nom in mb.PERIODES:
        if nom in ("NASDAQCOM", "NIKKEI225"):
            mb_cours = mb.cours
            mb.cours = lambda serie, f=mb.REG / "fred.csv": _cours_fred(serie, f)   # collecte quotidienne
            s = mb.Serie(nom)
            mb.cours = mb_cours
        else:
            s = mb.Serie(nom)
        Q = list(questions(s, figes[nom], DEBUT_CONFIRMATION))
        par[nom] = juger(Q) if Q else {"questions": 0}
        tout += Q
    return {"preenregistrement": "preenregistrements/marches-agitation.md", "partie": 2, "par_actif": par,
            "critere": juger(tout) if tout else {"questions": 0}}


def _cours_fred(serie: str, f: Path):
    pts = sorted((r["jour"], float(r["valeur"])) for r in csv.DictReader(open(f, encoding="utf-8"))
                 if r["serie"] == serie and r["valeur"] not in ("", ".") and float(r["valeur"]) > 0)
    return [j for j, _ in pts], np.array([v for _, v in pts])


def ecrire(nom: str, R: dict) -> None:
    f = mb.REG / nom
    if f.exists():
        raise SystemExit(f"registre/{nom} existe déjà : une seule passe (préenregistrement).")
    f.write_text(json.dumps(R, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    from datetime import datetime, timezone
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "epreuve":
        R, nom = epreuve(), "marches-agitation.json"
    elif mode == "confirmation":
        R, nom = confirmation(), "marches-agitation-b.json"
    else:
        raise SystemExit("mode : epreuve | confirmation")
    R["calcule"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    ecrire(nom, R)
    print(json.dumps({k: v for k, v in R.items() if k != "parametres_figes"}, ensure_ascii=False, indent=1))
