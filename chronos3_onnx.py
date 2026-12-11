"""Chronos-3 Small sans PyTorch : le réseau exporté en ONNX (ONNX Runtime) et, en numpy, la logique de
Chronos3Pipeline.predict (chronos-forecasting 3.0.0) pour le seul cas qu'emploie agitation_chronos3.py :
une série univariée, sans covariables, cross_learning=False, réglages par défaut (symmetric_averaging, context_upsampling,
clip_nonnegative, snap_integers, nan_context_fallback="zero" ; pas de trend_differencing), horizon court (pas de
déroulement au-delà de max_output_patches).

Demande de l'auteur (2026-12-11, 23 h 17) : faire tourner ONNX Runtime au lieu de PyTorch sur le serveur.
L'équivalence avec la bibliothèque d'origine est vérifiée par mise_au_point/chronos3_onnx_equivalence.py.
"""
from __future__ import annotations

import math

import numpy as np

PATCH = 16                  # output_patch_size
MAX_PATCHS = 64             # max_output_patches
FACTEUR = 4                 # upsampling_factor
HISTOIRE_MAX = 1024         # upsampling_max_history
CONTEXTE_MODELE = 32768     # context_length


class Chronos3Onnx:
    def __init__(self, chemin_onnx: str, niveaux: list[float]):
        import onnxruntime as ort
        self.session = ort.InferenceSession(chemin_onnx, providers=["CPUExecutionProvider"])
        self.niveaux = np.asarray(niveaux, dtype=float)

    def _reseau(self, contexte: np.ndarray, n_patchs: int) -> np.ndarray:
        """contexte (2, T) → quantiles (2, niveaux, n_patchs·16), monotones (cummax refait ici, hors du graphe).
        Relecture indépendante : l'export a figé la branche « longueur multiple de 16 » de la découpe en patchs → on
        remplit à gauche avec des NaN jusqu'au multiple de 16, ce que fait la découpe d'origine (équivalent vérifié)."""
        reste = (-contexte.shape[1]) % PATCH
        if reste:
            contexte = np.concatenate([np.full((contexte.shape[0], reste), np.nan), contexte], axis=1)
        fc = np.full((contexte.shape[0], n_patchs * PATCH), np.nan, dtype=np.float32)
        q = self.session.run(None, {"context": contexte.astype(np.float32), "future_covariates": fc})[0]
        return np.maximum.accumulate(q, axis=1)

    def predict(self, cible: np.ndarray, longueur: int) -> np.ndarray:
        """(niveaux, longueur) : quantiles de la série ``cible`` (1-d, NaN admis) sur ``longueur`` pas."""
        x = np.asarray(cible, dtype=np.float32).astype(np.float64)[-CONTEXTE_MODELE:]  # la bibliothèque lit en float32
        if not np.isfinite(x).any():
            return np.zeros((len(self.niveaux), longueur))
        observes = np.isfinite(x)
        histoire = len(x) - int(np.argmax(observes))
        sur = (FACTEUR * longueur <= MAX_PATCHS * PATCH) and histoire <= min(HISTOIRE_MAX, CONTEXTE_MODELE // FACTEUR)
        if sur:
            garde = min(HISTOIRE_MAX, CONTEXTE_MODELE // FACTEUR)
            ctx, facteur = np.repeat(x[-garde:], FACTEUR), FACTEUR
        else:
            ctx, facteur = x, 1
        h = facteur * longueur
        n = min(math.ceil(h / PATCH), MAX_PATCHS)
        if n * PATCH < h:
            raise ValueError("horizon trop long pour ce portage (déroulement non porté)")
        q = self._reseau(np.stack([ctx, -ctx]), n)[:, :, :h]
        q = q.reshape(2, q.shape[1], longueur, facteur).mean(-1)
        directe, miroir = q[0], -q[1][::-1]
        plancher_zero = np.nanmin(np.where(observes, x, np.inf)) == 0
        p = directe if plancher_zero else (directe + miroir) / 2
        observe = np.nan_to_num(x, nan=0.0)
        if (observe >= 0).all():
            p = np.maximum(p, 0.0)
        if (observe == np.round(observe)).all():
            p = np.round(p)
        return p
