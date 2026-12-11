"""Équivalence Chronos-3 : bibliothèque d'origine (PyTorch) contre portage ONNX Runtime + numpy (chronos3_onnx.py),
sur les vraies séries de agitation_chronos3.py : 3 actifs × 12 dates de fin × 9 longueurs. Lancé dans l'espace de travail
le 2026-12-11 (résultat : registre/chronos3-onnx-equivalence.json).
    PYTHONPATH=. <env>/bin/python mise_au_point/chronos3_onnx_equivalence.py <chemin du .onnx>"""
import json
import sys

import numpy as np
import torch
from chronos import BaseChronosPipeline

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import seuils_prix as sp  # noqa: E402
from agitation_chronos3 import ACTIFS, CONTEXTE, sigmas  # noqa: E402
from chronos3_onnx import Chronos3Onnx  # noqa: E402

pipe = BaseChronosPipeline.from_pretrained("amazon/chronos-3-small", device_map="cpu", dtype=torch.float32)
niveaux = np.asarray([float(x) for x in pipe.quantiles])
port = Chronos3Onnx(sys.argv[1], list(niveaux))
LONGUEURS = (1, 2, 5, 7, 16, 22, 30, 63, 90)
pire_sigma, pire_q, n = 0.0, 0.0, 0
for a in ACTIFS:
    pts = [v for _, v in sp.points(a) if v > 0]
    for fin in np.linspace(max(CONTEXTE, len(pts) - 300 * 11), len(pts), 12).astype(int):
        cible = np.asarray(pts[fin - CONTEXTE:fin], dtype=float)
        for k in LONGUEURS:
            ref = pipe.predict([{"target": cible}], prediction_length=k, cross_learning=False)[0][0].numpy()
            p = port.predict(cible, k)
            s_ref, s_p = sigmas(ref[:, -1:], niveaux)[0], sigmas(p[:, -1:], niveaux)[0]
            pire_sigma = max(pire_sigma, abs(s_p - s_ref) / s_ref)
            pire_q = max(pire_q, float((np.abs(p - ref) / np.abs(ref).clip(1e-9)).max()))
            n += 1
print(json.dumps({"cas": n, "ecart_relatif_max_sigma": pire_sigma, "ecart_relatif_max_quantiles": pire_q}))
