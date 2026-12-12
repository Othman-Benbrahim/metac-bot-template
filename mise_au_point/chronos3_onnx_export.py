"""Export de Chronos-3 Small en ONNX (demande de l'auteur, 2026-12-11, 23 h 17 : ONNX Runtime au lieu de PyTorch).
Lancé UNE fois par serveur/chronos3_installer.sh dans un environnement temporaire (PyTorch, supprimé ensuite).
    python mise_au_point/chronos3_onnx_export.py <dossier de sortie>
Écrit chronos3_small.onnx (+ .onnx.data) et niveaux.json, puis compare le portage (chronos3_onnx.py) à la bibliothèque
d'origine sur quelques séries ; code de sortie 1 si l'écart relatif sur σ dépasse 1e-3.
Seule différence avec le réseau d'origine : la monotonie finale des quantiles (cummax, sans équivalent ONNX) est retirée
du graphe et refaite par chronos3_onnx.py.
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

import numpy as np
import torch
from chronos import BaseChronosPipeline

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
MODELE = "amazon/chronos-3-small"


def exporter(dossier: Path):
    pipe = BaseChronosPipeline.from_pretrained(MODELE, device_map="cpu", dtype=torch.float32)
    m, P = pipe.model.eval(), pipe.model_output_patch_size

    class Coeur(torch.nn.Module):
        def __init__(s, m):
            super().__init__()
            s.m = m

        def forward(s, context, future_covariates):
            n = future_covariates.shape[-1] // P
            return s.m(context=context, group_ids=None, future_covariates=future_covariates,
                       num_output_patches=n).quantile_preds

    V = collections.namedtuple("V", "values")
    origine = torch.Tensor.cummax
    torch.Tensor.cummax = lambda self, dim: V(self)
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        lot, tlen, npatch = (torch.export.Dim("batch", min=2, max=64), torch.export.Dim("tlen", min=32, max=8192),
                             torch.export.Dim("npatch", min=1, max=64))
        torch.onnx.export(Coeur(m), (torch.randn(2, 2048).cumsum(-1) + 100, torch.full((2, 5 * P), float("nan"))),
                          str(dossier / "chronos3_small.onnx"), dynamo=True, external_data=True,
                          input_names=["context", "future_covariates"], output_names=["quantiles"],
                          dynamic_shapes={"context": {0: lot, 1: tlen}, "future_covariates": {0: lot, 1: npatch * P}})
    finally:
        torch.Tensor.cummax = origine
    niveaux = [float(x) for x in pipe.quantiles]
    (dossier / "niveaux.json").write_text(json.dumps({"modele": MODELE, "niveaux": niveaux}), encoding="utf-8")
    return pipe, niveaux


def verifier(pipe, niveaux, dossier: Path) -> float:
    import seuils_prix as sp
    from agitation_chronos3 import ACTIFS, CONTEXTE, sigmas
    from chronos3_onnx import Chronos3Onnx
    port, pire, cas = Chronos3Onnx(str(dossier / "chronos3_small.onnx"), niveaux), 0.0, 0
    essais = [(a, n, k) for a in ACTIFS for n, ks in ((CONTEXTE, (1, 7, 30, 90)), (501, (7,)), (1025, (7,))) for k in ks]
    # la longueur de production (512) et deux longueurs non multiples de 4 ou de 16 (relecture indépendante)
    for a, longueur, k in essais:
        pts = [v for _, v in sp.points(a) if v > 0]
        if len(pts) < longueur:
            continue
        cible = np.asarray(pts[-longueur:], dtype=float)
        cas += 1
        ref = pipe.predict([{"target": cible}], prediction_length=k, cross_learning=False)[0][0].numpy()
        s_ref = sigmas(ref[:, -1:], np.asarray(niveaux))[0]
        s_p = sigmas(port.predict(cible, k)[:, -1:], np.asarray(niveaux))[0]
        pire = max(pire, abs(s_p - s_ref) / s_ref)
    return pire if cas else float("inf")                    # aucun cas contrôlé = échec


if __name__ == "__main__":
    # export dans un dossier provisoire ; déplacé vers le dossier final seulement si le contrôle réussit (relecture)
    import shutil
    d = Path(sys.argv[1])
    prov = d.with_name(d.name + ".provisoire")
    shutil.rmtree(prov, ignore_errors=True)
    try:
        pipe, niveaux = exporter(prov)
        e = verifier(pipe, niveaux, prov)
    except BaseException:
        shutil.rmtree(prov, ignore_errors=True)
        raise
    print(f"export : {prov} ; écart relatif max sur σ (portage contre bibliothèque) = {e:.2e}")
    if e > 1e-3:
        shutil.rmtree(prov, ignore_errors=True)
        sys.exit(1)
    shutil.rmtree(d, ignore_errors=True)
    prov.rename(d)
    print(f"installé : {d}")
