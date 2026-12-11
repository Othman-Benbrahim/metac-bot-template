"""Essai « Chronos-2 réentraîné pour l'agitation » (preenregistrements/chronos2-reentraine-agitation.md, validé par
l'auteur le 2026-12-11 à 23 h 51 ; précisions techniques écrites avant tout calcul). UNE seule passe.
    PYTHONPATH=. <env>/bin/python mise_au_point/chronos2_reentraine_agitation.py
Tenant du titre : la brique avec l'agitation de Chronos-3 (même lecture que l'étape 1, bras « seul »).
Bras : Chronos-2 tel quel ; Chronos-2 réentraîné sur nos séries quotidiennes de marché arrêtées au 2025-10-31.
"""
from __future__ import annotations

import functools
import gc
import json
import math
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import micro_boursieres as mbo  # noqa: E402
import seuils_prix as sp  # noqa: E402
from mise_au_point import chronos3_agitation as c3a  # noqa: E402
from mise_au_point import marches_bots as mb  # noqa: E402
from mise_au_point import marches_largeur as ml  # noqa: E402

sp.series = functools.lru_cache(maxsize=1)(sp.series)
ACTIFS = c3a.ACTIFS
DEBUT, FIN_ENTRAINEMENT, CONTEXTE = "2025-11-03", "2025-10-31", 512
c3a.DEBUT = DEBUT                               # départs : premier jour coté de chaque semaine ISO dès le 2025-11-03
SORTIE = Path("registre/chronos2-reentraine-agitation.json")
SCRATCH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/chronos2-reentraine")
# réglages du réentraînement : voir les précisions techniques du préenregistrement
REGLAGES = {"prediction_length": 64, "context_length": 512, "finetune_mode": "full", "learning_rate": 1e-6,
            "num_steps": 1000, "batch_size": 16}


def donnees_entrainement() -> dict[str, np.ndarray]:
    out = {}
    for nom in mbo.CIBLES:
        pts = [(j, v) for j, v in mbo.cours_cible(nom) if j <= FIN_ENTRAINEMENT]
        if nom in mbo.MENSUELLES or len(pts) < 1000:      # or : quotidien indisponible ici → écarté (précisions)
            continue
        out[nom] = np.asarray([v for _, v in pts], dtype=float)
    return out


def lots_de(s: mb.Serie, h: int) -> list[tuple[int, dict, int]]:
    lots = []
    for i in c3a.departs(s.jours):
        o = ml.issues(s.jours, s.P, i, h)
        if o:
            j = int(np.searchsorted(s.jours, o["fin"], side="right")) - 1
            lots.append((i, o, j - i))
    return lots


def sigmas(pipe, s: mb.Serie, h: int, lots) -> dict[int, float]:
    """σ annualisée par départ, lue comme à l'étape 1 : un appel par lot à la longueur la plus longue, quantiles 16/84 %
    interpolés au pas de l'issue."""
    niveaux = np.asarray([float(q) for q in pipe.quantiles])
    Hmax = max(p for _, _, p in lots)
    entrees = [{"target": np.asarray(s.P[i - CONTEXTE + 1:i + 1], dtype=float)} for i, _, _ in lots]
    out = {}
    for (i, o, pas), y in zip(lots, pipe.predict(entrees, prediction_length=Hmax, cross_learning=False)):
        q = y.detach().cpu().numpy()[0, :, pas - 1]
        q16, q84 = np.interp(0.16, niveaux, q), np.interp(0.84, niveaux, q)
        t = max(sp.annees((date.fromisoformat(s.jours[i]) + timedelta(days=1)).isoformat(),
                          (date.fromisoformat(s.jours[i]) + timedelta(days=h)).isoformat()), 1 / 365)
        out[i] = max(1e-6, (math.log(max(q84, 1e-12)) - math.log(max(q16, 1e-12))) / 2) / math.sqrt(t)
    return out


def principal() -> dict:
    import torch
    from chronos import BaseChronosPipeline
    t0 = time.time()
    torch.manual_seed(20261211)
    series = {n: mb.Serie(n) for n in ACTIFS}
    lots = {(n, h): lots_de(series[n], h) for n in ACTIFS for h in ml.HORIZONS}
    lots = {k: v for k, v in lots.items() if v}

    # 1. réentraînement (données ≤ 2025-10-31 seulement)
    D = donnees_entrainement()
    print("séries d'entraînement :", {k: len(v) for k, v in D.items()}, flush=True)
    c2 = BaseChronosPipeline.from_pretrained("amazon/chronos-2", device_map="cpu", dtype=torch.float32)
    ft = c2.fit(list(D.values()), output_dir=str(SCRATCH), remove_printer_callback=True, **REGLAGES)
    print(f"réentraînement fini : {time.time() - t0:.0f} s", flush=True)

    # 2. agitation de chaque modèle, un modèle à la fois (mémoire)
    sig = {}
    for nom_bras, charger in (("chronos2_reentraine", lambda: ft), ("chronos2", lambda: c2),
                              ("chronos3", lambda: BaseChronosPipeline.from_pretrained(
                                  "amazon/chronos-3-small", device_map="cpu", dtype=torch.float32))):
        pipe = charger()
        for (n, h), L in lots.items():
            for i, v in sigmas(pipe, series[n], h, L).items():
                sig[(nom_bras, n, h, i)] = v
        print(f"{nom_bras} : {time.time() - t0:.0f} s", flush=True)
        del pipe
        if nom_bras == "chronos2_reentraine":
            del ft
        elif nom_bras == "chronos2":
            del c2
        gc.collect()

    # 3. questions
    Q = []
    for (n, h), L in lots.items():
        s = series[n]
        for i, o, _ in L:
            for sgn in (1, -1):
                for x in ml.ECARTS:
                    K, haut = float(s.P[i]) * (1 + sgn * x), sgn > 0
                    for forme in ("date", "touche"):
                        y = (int(o["s_fin"] > K) if haut else int(o["s_fin"] < K)) if forme == "date" else \
                            (int(o["max"] >= K) if haut else int(o["min"] <= K))
                        lig = {"actif": n, "depart": s.jours[i], "h": h, "x": sgn * x, "forme": forme, "y": y}
                        for b in ("chronos3", "chronos2", "chronos2_reentraine"):
                            lig[b] = c3a.proba(n, s, i, h, K, haut, forme, sig[(b, n, h, i)])
                        if all(lig[b] is not None for b in ("chronos3", "chronos2", "chronos2_reentraine")):
                            Q.append(lig)
    R = {"preenregistrement": "preenregistrements/chronos2-reentraine-agitation.md", "questions": len(Q),
         "departs": len({(q["actif"], q["depart"]) for q in Q}), "reglages": REGLAGES,
         "series_entrainement": sorted(D), "perte_tenant": float(np.mean([ml.perte(q["chronos3"], q["y"]) for q in Q])),
         "bras": {}}
    for b in ("chronos2", "chronos2_reentraine"):
        Dl = [(q["depart"][:7], ml.perte(q[b], q["y"]) - ml.perte(q["chronos3"], q["y"])) for q in Q]
        R["bras"][b] = {**c3a.tirer(Dl), "perte_bras": float(np.mean([ml.perte(q[b], q["y"]) for q in Q]))}
    H = ml.holm({b: v["p"] for b, v in R["bras"].items()})
    for b, v in R["bras"].items():
        v["p_holm"] = H[b]
        v["bat_le_tenant"] = bool(v["delta"] < 0 and v["ic"][1] < 0 and H[b] < 0.05)
    g = sorted((b for b, v in R["bras"].items() if v["bat_le_tenant"]), key=lambda b: R["bras"][b]["delta"])
    R["verdict"] = (f"{g[0]} candidat pour remplacer Chronos-3 dans la brique (procédure habituelle)" if g else
                    "aucun bras ne bat Chronos-3 : Chronos-3 reste en place, dossier du réentraînement fermé")
    R["detail"] = {f"{n}|{h}|{f}": {"n": len(sel), **{b: float(np.mean([ml.perte(q[b], q["y"]) - ml.perte(q["chronos3"], q["y"])
                                                                        for q in sel])) for b in R["bras"]}}
                   for n in ACTIFS for h in ml.HORIZONS for f in ("date", "touche")
                   for sel in [[q for q in Q if q["actif"] == n and q["h"] == h and q["forme"] == f]] if sel}
    R["duree_s"] = round(time.time() - t0)
    SORTIE.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    R = principal()
    print(json.dumps({k: v for k, v in R.items() if k != "detail"}, ensure_ascii=False, indent=1))
