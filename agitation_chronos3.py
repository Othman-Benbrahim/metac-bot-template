"""Table quotidienne de l'agitation par Chronos-3, lue par la brique des prix (seuils_prix.estimer).

Essai préenregistré preenregistrements/chronos3-agitation.md (validé par l'auteur le 2026-12-11 à 21 h 24) : le bras
« Chronos-3 seul » bat la brique (δ −0,0144 [−0,0215 ; −0,0081], Holm 0,000 ; registre/chronos3-agitation.json).
Accord de l'auteur pour l'intégration (2026-12-11, 21 h 58), avec exception pour le poids de PyTorch sur le serveur.

Même calcul que l'essai : Chronos-3 Small (Apache 2.0), les 512 dernières clôtures, `predict` avec
`cross_learning=False` ; pour chaque pas k (1 à 90) : appel avec la longueur k et σ_horizon(k) = (ln q84 − ln q16) / 2 au dernier pas, quantiles interpolés entre les niveaux du
modèle. Actifs testés ET couverts par la brique : NASDAQCOM, CBBTCUSD, CBETHUSD. La brique n'emploie
la table que si elle a été calculée sur la même dernière clôture qu'elle, et pour des horizons de 90 jours au plus
(horizons testés : 7, 30, 90 jours).
Écart connu avec l'essai (relecture indépendante, 2e passage) : l'essai faisait un appel par lot de départs, à la longueur
la plus longue du lot (NASDAQ : 5, 22, 63 pas), et lisait parfois 1 à 4 pas avant la fin de l'appel (NASDAQ : dernier pas
lu dans 82 % des cas à 7 jours, 41 % à 30 jours, 30 % à 90 jours ; cryptos : toujours le dernier pas). Ce choix du lot
n'est pas reproductible question par question ; la table lit toujours le dernier pas d'un appel à la bonne longueur.

Lancé sur le serveur, sans PyTorch (demande de l'auteur, 23 h 17) : ONNX Runtime + numpy, dans un environnement à part
installé une fois par serveur/chronos3_installer.sh, qui exporte aussi le réseau dans ~/modeles/chronos3 :
    PYTHONPATH=. ~/venv-chronos3-onnx/bin/python agitation_chronos3.py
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
DOSSIER_ONNX = Path.home() / "modeles" / "chronos3"


def sigmas(q: np.ndarray, niveaux: np.ndarray) -> list[float]:
    """q : (niveaux, pas) de prix → σ_horizon par pas."""
    out = []
    for k in range(q.shape[1]):
        q16, q84 = float(np.interp(0.16, niveaux, q[:, k])), float(np.interp(0.84, niveaux, q[:, k]))
        out.append(round(max(1e-6, (math.log(max(q84, 1e-12)) - math.log(max(q16, 1e-12))) / 2), 6))
    return out


def principal() -> dict:
    # 2026-12-11 (demande de l'auteur, 23 h 17) : ONNX Runtime au lieu de PyTorch — le réseau exporté une fois par
    # serveur/chronos3_installer.sh, la logique de Chronos3Pipeline.predict portée en numpy (chronos3_onnx.py ; écart
    # relatif ≤ 5e-5 sur σ, registre/chronos3-onnx-equivalence.json)
    from chronos3_onnx import Chronos3Onnx
    info = json.loads((DOSSIER_ONNX / "niveaux.json").read_text(encoding="utf-8"))
    niveaux = np.asarray(info["niveaux"], dtype=float)
    pipe = Chronos3Onnx(str(DOSSIER_ONNX / "chronos3_small.onnx"), list(niveaux))
    R = {"modele": MODELE, "moteur": "onnxruntime", "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
         "essai": "preenregistrements/chronos3-agitation.md", "actifs": {}}
    for a in ACTIFS:
        pts = [(j, v) for j, v in sp.points(a) if v > 0]
        if len(pts) < CONTEXTE:
            continue
        cible = np.asarray([v for _, v in pts[-CONTEXTE:]], dtype=float)
        # relecture indépendante : les quantiles au pas k dépendent de la longueur demandée → un appel par longueur k,
        # dernier pas lu (écart avec l'essai : voir l'en-tête)
        sig = []
        for k in range(1, PAS_MAX + 1):
            sig.append(sigmas(pipe.predict(cible, k)[:, k - 1:k], niveaux)[0])
        R["actifs"][a] = {"derniere_cloture": pts[-1][0], "sigma_horizon": sig}
        print(f"{a} : clôture du {pts[-1][0]}, σ à 1/30/90 pas = "
              f"{R['actifs'][a]['sigma_horizon'][0]:.4f} / {R['actifs'][a]['sigma_horizon'][29]:.4f} / "
              f"{R['actifs'][a]['sigma_horizon'][89]:.4f}")
    SORTIE.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    principal()
