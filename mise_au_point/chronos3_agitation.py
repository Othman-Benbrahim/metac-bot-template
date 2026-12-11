"""Essai « Chronos-3 pour l'agitation de la brique des prix » (preenregistrements/chronos3-agitation.md, validé par
l'auteur le 2026-12-11 à 21 h 24 ; précisions techniques écrites avant tout calcul). UNE seule passe.
    PYTHONPATH=. <env>/bin/python mise_au_point/chronos3_agitation.py
"""
from __future__ import annotations

import functools
import json
import math
import sys
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import seuils_prix as sp  # noqa: E402
from mise_au_point import marches_bots as mb  # noqa: E402
from mise_au_point import marches_largeur as ml  # noqa: E402

sp.series = functools.lru_cache(maxsize=1)(sp.series)      # lecture du fichier une seule fois (même calcul)
ACTIFS = ("NASDAQCOM", "NIKKEI225", "CBBTCUSD", "CBETHUSD")
DEBUT, CONTEXTE, GRAINE, TIRAGES = "2025-02-03", 512, 20261211, 2000
SORTIE = Path("registre/chronos3-agitation.json")


def departs(jours: list[str]) -> list[int]:
    out, vues = [], set()
    for i, j in enumerate(jours):
        if j < DEBUT or i < CONTEXTE - 1:
            continue
        sem = date.fromisoformat(j).isocalendar()[:2]
        if sem not in vues:
            vues.add(sem)
            out.append(i)
    return out


def proba(nom: str, s: mb.Serie, i: int, h: int, K: float, haut: bool, forme: str, sigma_remplacee: float | None) -> float | None:
    jour = (date.fromisoformat(s.jours[i]) + timedelta(days=1)).isoformat()
    fin = (date.fromisoformat(s.jours[i]) + timedelta(days=h)).isoformat()
    if nom in sp.ACTIFS:
        ancien = sp.etat
        if sigma_remplacee is not None:
            sp.etat = lambda serie, avant, fenetre=30, _a=ancien: (lambda e: (e[0], sigma_remplacee) if e else None)(_a(serie, avant, fenetre))
        try:
            e = sp.estimer("", jour, fin, {"actif": nom, "k": K, "type": forme, "au_dessus": haut, "juge": "cloture",
                                           "lu_par": "modele", "echeance": fin})
        finally:
            sp.etat = ancien
        return None if e is None else float(e["p"])
    r = np.diff(np.log(s.P[max(0, i - 30):i + 1]))
    sigma = sigma_remplacee if sigma_remplacee is not None else float(np.std(r, ddof=1)) * math.sqrt(252)
    t = max(sp.annees(jour, fin), 1 / 365)
    nu = sp.nu_seuil(nom, t)
    s0 = float(s.P[i])
    if forme == "date":
        p = sp.p_a_la_date(s0, K, sigma, t, haut, nu)
    else:
        p = sp.p_atteint_avant(s0, K, sigma, t, nu, 252)
    return min(0.99, max(0.01, p))


def tirer(D: list[tuple[str, float]]) -> dict:
    par = defaultdict(lambda: [0.0, 0])
    for m, d in D:
        par[m][0] += d
        par[m][1] += 1
    M = sorted(par)
    S, C = np.array([par[m][0] for m in M]), np.array([par[m][1] for m in M])
    rng = np.random.default_rng(GRAINE)
    t = np.array([S[ix].sum() / C[ix].sum() for ix in (rng.integers(0, len(M), len(M)) for _ in range(TIRAGES))])
    return {"questions": len(D), "mois": len(M), "delta": float(S.sum() / C.sum()),
            "ic": [float(np.percentile(t, 2.5)), float(np.percentile(t, 97.5))], "p": float(np.mean(t >= 0))}


def principal() -> dict:
    import torch
    from chronos import BaseChronosPipeline
    t0 = time.time()
    pipe = BaseChronosPipeline.from_pretrained("amazon/chronos-3-small", device_map="cpu", torch_dtype=torch.float32)
    niveaux = np.asarray([float(q) for q in pipe.quantiles])
    Q = []
    for nom in ACTIFS:
        s = mb.Serie(nom)
        appui = s.vente if nom in ("NASDAQCOM", "NIKKEI225") else s.fin
        for h in ml.HORIZONS:
            lots = []
            for i in departs(s.jours):
                o = ml.issues(s.jours, s.P, i, h)
                if o:
                    j = int(np.searchsorted(s.jours, o["fin"], side="right")) - 1
                    lots.append((i, o, j - i))
            if not lots:
                continue
            Hmax = max(p for _, _, p in lots)
            sig = {}
            for bras in ("seul", "appui"):
                entrees = []
                for i, _, _ in lots:
                    cible = np.asarray(s.P[i - CONTEXTE + 1:i + 1], dtype=float)
                    if bras == "seul":
                        entrees.append({"target": cible})
                    else:
                        entrees.append({"target": cible, "past_covariates": {"agitation": np.asarray(appui[i - CONTEXTE + 1:i + 1], dtype=float)}})
                sorties = pipe.predict(entrees, prediction_length=Hmax, cross_learning=False)
                for (i, o, pas), y in zip(lots, sorties):
                    q = y.detach().cpu().numpy()[0, :, pas - 1]                  # (niveaux,) au pas de l'issue
                    q16, q84 = np.interp(0.16, niveaux, q), np.interp(0.84, niveaux, q)
                    t = max(sp.annees((date.fromisoformat(s.jours[i]) + timedelta(days=1)).isoformat(),
                                      (date.fromisoformat(s.jours[i]) + timedelta(days=h)).isoformat()), 1 / 365)
                    sh = max(1e-6, (math.log(max(q84, 1e-12)) - math.log(max(q16, 1e-12))) / 2)
                    sig[(bras, i)] = sh / math.sqrt(t)
            for i, o, pas in lots:
                for sgn in (1, -1):
                    for x in ml.ECARTS:
                        K = float(s.P[i]) * (1 + sgn * x)
                        haut = sgn > 0
                        for forme in ("date", "touche"):
                            if forme == "date":
                                y = int(o["s_fin"] > K) if haut else int(o["s_fin"] < K)
                            else:
                                y = int(o["max"] >= K) if haut else int(o["min"] <= K)
                            pb = proba(nom, s, i, h, K, haut, forme, None)
                            if pb is None:
                                continue
                            lig = {"actif": nom, "depart": s.jours[i], "h": h, "x": sgn * x, "forme": forme, "y": y,
                                   "brique": pb}
                            for bras in ("seul", "appui"):
                                lig[bras] = proba(nom, s, i, h, K, haut, forme, sig[(bras, i)])
                            Q.append(lig)
            print(f"{nom} h={h} : {len(lots)} départs, {time.time() - t0:.0f} s", flush=True)
    R = {"preenregistrement": "preenregistrements/chronos3-agitation.md", "questions": len(Q), "bras": {}}
    for b in ("seul", "appui"):
        D = [(q["depart"][:7], ml.perte(q[b], q["y"]) - ml.perte(q["brique"], q["y"])) for q in Q if q[b] is not None]
        R["bras"][b] = {**tirer(D), "perte_brique": float(np.mean([ml.perte(q["brique"], q["y"]) for q in Q])),
                        "perte_bras": float(np.mean([ml.perte(q[b], q["y"]) for q in Q if q[b] is not None]))}
    H = ml.holm({b: v["p"] for b, v in R["bras"].items()})
    for b, v in R["bras"].items():
        v["p_holm"] = H[b]
        v["bat_la_brique"] = bool(v["delta"] < 0 and v["ic"][1] < 0 and H[b] < 0.05)
    g = [b for b, v in R["bras"].items() if v["bat_la_brique"]]
    R["verdict"] = ("candidat pour l'agitation de la brique (procédure habituelle) ; étape 2 à préenregistrer : " + ", ".join(g)
                    if g else "aucun bras ne bat la brique : dossier de l'agitation par modèle de fondation fermé")
    R["detail"] = {f"{n}|{h}|{f}": {"n": len(sel), **{b: float(np.mean([ml.perte(q[b], q["y"]) - ml.perte(q["brique"], q["y"]) for q in sel]))
                                                      for b in ("seul", "appui")}}
                   for n in ACTIFS for h in ml.HORIZONS for f in ("date", "touche")
                   for sel in [[q for q in Q if q["actif"] == n and q["h"] == h and q["forme"] == f]] if sel}
    R["duree_s"] = round(time.time() - t0)
    SORTIE.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    R = principal()
    print(json.dumps({k: v for k, v in R.items() if k != "detail"}, ensure_ascii=False, indent=1))
