"""Essai « modèles de fondation contre brique des prix » (preenregistrements/modeles-fondation-prix.md, validé par
l'auteur le 2026-12-11 à 20 h 23 ; précisions techniques écrites avant tout calcul). UNE seule passe.

Concurrents : TS-ICL v2 (EDF, étalon seulement, licence non commerciale), Chronos-Bolt Small (Apache 2.0),
TimesFM 2.5 200M (Apache 2.0). Brique : seuils_prix.estimer tel qu'en service. Forme « à la date » seulement.
Lancé dans un environnement à part (PyTorch et paquets des modèles), depuis la racine du dépôt :
    PYTHONPATH=. <env>/bin/python mise_au_point/modeles_fondation_prix.py
"""
from __future__ import annotations

import bisect
import csv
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
from mise_au_point import marches_largeur as ml  # noqa: E402

import functools  # noqa: E402
sp.series = functools.lru_cache(maxsize=1)(sp.series)    # lecture du fichier une seule fois (même calcul, plus rapide)

ACTIFS = ("NASDAQCOM", "NIKKEI225", "CBBTCUSD", "CBETHUSD")
DEBUT, CONTEXTE, GRAINE, TIRAGES = "2023-01-02", 512, 20261211, 2000
NIVEAUX_10 = [round(0.1 * k, 1) for k in range(1, 10)]
NIVEAUX_99 = [round(0.01 * k, 2) for k in range(1, 100)]
PROPRE = {"chronos_bolt": "2024-12-01", "timesfm_2p5": "2025-10-01"}
SORTIE = Path("registre/modeles-fondation-prix.json")


# ------------------------------------------------------------------ données
def cours(nom: str) -> tuple[list[str], np.ndarray]:
    f = Path("registre") / ("humeur-indices.csv" if nom == "NIKKEI225" else "fred.csv")
    pts = sorted((r["jour"], float(r["valeur"])) for r in csv.DictReader(open(f, encoding="utf-8"))
                 if r["serie"] == nom and r["valeur"] not in ("", ".") and float(r["valeur"]) > 0)
    d = dict(pts)
    j = sorted(d)
    return j, np.array([d[x] for x in j])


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


def issue(jours: list[str], P: np.ndarray, i: int, h: int) -> tuple[int, float] | None:
    fin = (date.fromisoformat(jours[i]) + timedelta(days=h)).isoformat()
    if fin > jours[-1]:
        return None
    j = bisect.bisect_right(jours, fin) - 1
    return (j, float(P[j])) if j > i else None


# ------------------------------------------------------------------ brique
def p_brique(nom: str, jours: list[str], P: np.ndarray, i: int, h: int, K: float, haut: bool) -> float | None:
    jour = (date.fromisoformat(jours[i]) + timedelta(days=1)).isoformat()
    fin = (date.fromisoformat(jours[i]) + timedelta(days=h)).isoformat()
    if nom in sp.ACTIFS:
        e = sp.estimer("", jour, fin, {"actif": nom, "k": K, "type": "date", "au_dessus": haut, "juge": "cloture",
                                       "lu_par": "modele", "echeance": fin})
        return None if e is None else float(e["p"])
    # Nikkei : mêmes formules, sans dérive (précisions techniques)
    pts = P[max(0, i - 30):i + 1]
    r = np.diff(np.log(pts))
    sigma = float(np.std(r, ddof=1)) * math.sqrt(252)
    t = max(sp.annees(jour, fin), 1 / 365)
    p = sp.p_a_la_date(float(P[i]), K, sigma, t, haut, sp.nu_seuil(nom, t))
    return min(0.99, max(0.01, p))


# ------------------------------------------------------------------ quantiles → probabilité
def p_quantiles(valeurs: np.ndarray, niveaux: list[float], K: float, haut: bool) -> float:
    v = np.maximum.accumulate(np.asarray(valeurs, dtype=float))      # quantiles croissants
    q = np.asarray(niveaux, dtype=float)
    if K <= v[0]:
        pente = (q[1] - q[0]) / max(v[1] - v[0], 1e-12)
        F = q[0] - pente * (v[0] - K)
    elif K >= v[-1]:
        pente = (q[-1] - q[-2]) / max(v[-1] - v[-2], 1e-12)
        F = q[-1] + pente * (K - v[-1])
    else:
        F = float(np.interp(K, v, q))
    F = min(0.999, max(0.001, F))
    return 1 - F if haut else F


# ------------------------------------------------------------------ modèles
def charger_modeles():
    import torch
    torch.set_num_threads(max(1, __import__("os").cpu_count() or 4))
    M = {}
    from tsicl import TSICL
    ts = TSICL(checkpoint_version="tsicl-v2.ckpt")

    def f_ts(C, H):
        _, q = ts.forecast(inputs=C, prediction_length=H, quantile_levels=NIVEAUX_99, denormalize=True,
                           squeeze_output=False)
        q = q.detach().cpu().numpy() if hasattr(q, "detach") else np.asarray(q)
        return q, NIVEAUX_99
    M["ts_icl"] = f_ts

    from chronos import BaseChronosPipeline
    cb = BaseChronosPipeline.from_pretrained("amazon/chronos-bolt-small", device_map="cpu", torch_dtype=torch.float32)

    def f_cb(C, H):
        q, _ = cb.predict_quantiles(torch.tensor(C, dtype=torch.float32), prediction_length=H,
                                    quantile_levels=NIVEAUX_10)
        return q.numpy(), NIVEAUX_10
    M["chronos_bolt"] = f_cb

    import timesfm
    tf = timesfm.TimesFM_2p5_200M_torch.from_pretrained("google/timesfm-2.5-200m-pytorch")
    tf.compile(timesfm.ForecastConfig(max_context=CONTEXTE, max_horizon=128, normalize_inputs=True,
                                      use_continuous_quantile_head=True, fix_quantile_crossing=True))

    def f_tf(C, H):
        _, q = tf.forecast(horizon=H, inputs=[c for c in C])
        return np.asarray(q)[:, :, 1:], NIVEAUX_10                  # colonne 0 : moyenne ; puis 0,1 … 0,9
    M["timesfm_2p5"] = f_tf
    return M


def forme_bqn(q: np.ndarray, B: int, H: int, nq: int) -> np.ndarray:
    """Remet les quantiles en (lot, pas, niveaux)."""
    q = np.asarray(q)
    if q.ndim == 4 and q.shape[1] == 1:                              # TS-ICL : (lot, variable, pas, niveaux)
        q = q[:, 0]
    if q.ndim == 2:
        q = q[None]
    if q.shape == (B, nq, H) and nq != H:
        q = np.transpose(q, (0, 2, 1))
    assert q.shape[0] == B and q.shape[2] == nq and q.shape[1] >= H, q.shape
    return q


# ------------------------------------------------------------------ rééchantillonnage
def tirer(D: list[tuple[str, float]], niveau: float = 95.0) -> dict:
    par = defaultdict(lambda: [0.0, 0])
    for m, d in D:
        par[m][0] += d
        par[m][1] += 1
    M = sorted(par)
    S, C = np.array([par[m][0] for m in M]), np.array([par[m][1] for m in M])
    rng = np.random.default_rng(GRAINE)
    t = np.array([S[ix].sum() / C[ix].sum() for ix in (rng.integers(0, len(M), len(M)) for _ in range(TIRAGES))])
    lo, hi = (2.5, 97.5) if niveau == 95.0 else (5.0, 95.0)          # IC à 95 % ou à 90 %
    return {"questions": len(D), "mois": len(M), "delta": float(S.sum() / C.sum()),
            "ic": [float(np.percentile(t, lo)), float(np.percentile(t, hi))],
            "p": float(np.mean(t >= 0))}


def principal() -> dict:
    t0 = time.time()
    M = charger_modeles()
    Q = []
    for nom in ACTIFS:
        jours, P = cours(nom)
        D = departs(jours)
        for h in ml.HORIZONS:
            lots = [(i, issue(jours, P, i, h)) for i in D]
            lots = [(i, o) for i, o in lots if o]
            if not lots:
                continue
            Hmax = max(o[0] - i for i, o in lots)
            C = np.stack([P[i - CONTEXTE + 1:i + 1] for i, _ in lots])
            preds = {}
            for m, f in M.items():
                qs, niv = [], None
                for a in range(0, len(C), 64):
                    q, niv = f(C[a:a + 64], Hmax)
                    qs.append(forme_bqn(q, len(C[a:a + 64]), Hmax, len(niv)))
                preds[m] = (np.concatenate(qs), niv)
            for b, (i, (j, s_fin)) in enumerate(lots):
                pas = j - i
                for sgn in (1, -1):
                    for x in ml.ECARTS:
                        K = float(P[i]) * (1 + sgn * x)
                        haut = sgn > 0
                        y = int(s_fin > K) if haut else int(s_fin < K)
                        pb = p_brique(nom, jours, P, i, h, K, haut)
                        if pb is None:
                            continue
                        lig = {"actif": nom, "depart": jours[i], "h": h, "x": sgn * x, "y": y, "brique": pb}
                        for m, (q, niv) in preds.items():
                            lig[m] = p_quantiles(q[b, pas - 1], niv, K, haut)
                        Q.append(lig)
            print(f"{nom} h={h} : {len(lots)} départs, {time.time() - t0:.0f} s", flush=True)
    R = {"preenregistrement": "preenregistrements/modeles-fondation-prix.md", "questions": len(Q), "concurrents": {}}
    for m in ("ts_icl", "chronos_bolt", "timesfm_2p5"):
        D = [(q["depart"][:7], ml.perte(q[m], q["y"]) - ml.perte(q["brique"], q["y"])) for q in Q]
        R["concurrents"][m] = {"complet": tirer(D),
                               "perte_brique": float(np.mean([ml.perte(q["brique"], q["y"]) for q in Q])),
                               "perte_concurrent": float(np.mean([ml.perte(q[m], q["y"]) for q in Q]))}
    H = ml.holm({m: v["complet"]["p"] for m, v in R["concurrents"].items()})
    a_confirmer = []
    for m, v in R["concurrents"].items():
        c = v["complet"]
        v["p_holm"] = H[m]
        v["bat_la_brique"] = bool(c["delta"] < 0 and c["ic"][1] < 0 and H[m] < 0.05)
        if v["bat_la_brique"] and m in PROPRE:
            a_confirmer.append(m)
    if a_confirmer:
        for m in a_confirmer:
            D = [(q["depart"][:7], ml.perte(q[m], q["y"]) - ml.perte(q["brique"], q["y"])) for q in Q
                 if q["depart"] >= PROPRE[m]]
            R["concurrents"][m]["confirmation"] = tirer(D, niveau=90.0)
        Hc = ml.holm({m: R["concurrents"][m]["confirmation"]["p"] for m in a_confirmer})
        for m in a_confirmer:
            c = R["concurrents"][m]["confirmation"]
            c["p_holm"] = Hc[m]
            c["confirme"] = bool(c["delta"] < 0 and c["ic"][1] < 0 and Hc[m] < 0.05)
    ts = R["concurrents"]["ts_icl"]
    libres = [m for m in PROPRE if R["concurrents"][m].get("confirmation", {}).get("confirme")]
    R["verdict"] = {
        "ts_icl": "bat la brique — à confirmer en avant (6 mois de prévisions scellées)" if ts["bat_la_brique"] else
                  "ne bat pas la brique : dossier fermé",
        "modeles_libres_confirmes": libres,
        "decision": ("candidat pour le bot (procédure habituelle) : " + ", ".join(libres)) if libres else
                    ("seul TS-ICL bat la brique : question de licence pour l'auteur" if ts["bat_la_brique"] else
                     "aucun concurrent ne bat la brique")}
    R["par_actif_horizon"] = {}
    for nom in ACTIFS:
        for h in ml.HORIZONS:
            sel = [q for q in Q if q["actif"] == nom and q["h"] == h]
            if sel:
                R["par_actif_horizon"][f"{nom}|{h}"] = {"n": len(sel), **{m: float(np.mean(
                    [ml.perte(q[m], q["y"]) - ml.perte(q["brique"], q["y"]) for q in sel]))
                    for m in ("ts_icl", "chronos_bolt", "timesfm_2p5")}}
    R["duree_s"] = round(time.time() - t0)
    SORTIE.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    R = principal()
    print(json.dumps({k: v for k, v in R.items() if k != "par_actif_horizon"}, ensure_ascii=False, indent=1))
