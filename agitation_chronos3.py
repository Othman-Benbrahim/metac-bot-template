"""Table quotidienne de l'agitation par Chronos-3, lue par la brique des prix (seuils_prix.estimer).

Essai préenregistré preenregistrements/chronos3-agitation.md (validé par l'auteur le 2026-12-11 à 21 h 24) : le bras
« Chronos-3 seul » bat la brique (δ −0,0144 [−0,0215 ; −0,0081], Holm 0,000 ; registre/chronos3-agitation.json).
Accord de l'auteur pour l'intégration (2026-12-11, 21 h 58), avec exception pour le poids de PyTorch sur le serveur.

Même calcul que l'essai : Chronos-3 Small (Apache 2.0), les 512 dernières clôtures, `predict` avec
`cross_learning=False` ; pour chaque pas k (1 à 90) : σ_horizon(k) = (ln q84 − ln q16) / 2, quantiles interpolés entre
les niveaux du modèle. Actifs testés ET couverts par la brique : NASDAQCOM, CBBTCUSD, CBETHUSD. La brique n'emploie
la table que si elle a été calculée sur la même dernière clôture qu'elle, et pour des horizons de 90 jours au plus
(horizons testés : 7, 30, 90 jours).

Lancé sur le serveur, dans un environnement à part (PyTorch, chronos-forecasting 3.0.0) :
    uv run --with chronos-forecasting==3.0.0 python agitation_chronos3.py
Écrit registre/agitation-chronos3.json (petit fichier ; le bot n'a pas besoin de PyTorch).
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import seuils_prix as sp

ACTIFS = ("NASDAQCOM", "CBBTCUSD", "CBETHUSD")
CONTEXTE, PAS_MAX = 512, 90
SORTIE = Path("registre/agitation-chronos3.json")
MODELE = "amazon/chronos-3-small"


def sigmas(q: np.ndarray, niveaux: np.ndarray) -> list[float]:
    """q : (niveaux, pas) de prix → σ_horizon par pas."""
    out = []
    for k in range(q.shape[1]):
        q16, q84 = float(np.interp(0.16, niveaux, q[:, k])), float(np.interp(0.84, niveaux, q[:, k]))
        out.append(round(max(1e-6, (math.log(max(q84, 1e-12)) - math.log(max(q16, 1e-12))) / 2), 6))
    return out


def principal() -> dict:
    import torch
    from chronos import BaseChronosPipeline
    pipe = BaseChronosPipeline.from_pretrained(MODELE, device_map="cpu", torch_dtype=torch.float32)
    niveaux = np.asarray([float(x) for x in pipe.quantiles])
    R = {"modele": MODELE, "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
         "essai": "preenregistrements/chronos3-agitation.md", "actifs": {}}
    for a in ACTIFS:
        pts = [(j, v) for j, v in sp.points(a) if v > 0]
        if len(pts) < CONTEXTE:
            continue
        cible = np.asarray([v for _, v in pts[-CONTEXTE:]], dtype=float)
        y = pipe.predict([{"target": cible}], prediction_length=PAS_MAX, cross_learning=False)[0]
        R["actifs"][a] = {"derniere_cloture": pts[-1][0], "sigma_horizon": sigmas(y.detach().cpu().numpy()[0], niveaux)}
        print(f"{a} : clôture du {pts[-1][0]}, σ à 1/30/90 pas = "
              f"{R['actifs'][a]['sigma_horizon'][0]:.4f} / {R['actifs'][a]['sigma_horizon'][29]:.4f} / "
              f"{R['actifs'][a]['sigma_horizon'][89]:.4f}")
    SORTIE.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    principal()
