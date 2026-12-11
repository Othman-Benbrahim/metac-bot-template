"""Portage numpy de Chronos3Pipeline.predict (chronos3_onnx.py) : logique autour du réseau, avec un faux réseau.
L'équivalence avec le vrai réseau est vérifiée à part (mise_au_point/chronos3_onnx_equivalence.py, et à l'export)."""
import numpy as np
import pytest

import chronos3_onnx as c3

NIV = [0.1, 0.5, 0.9]


class FausseSession:
    """Quantiles = dernière valeur du contexte + (niveau − 0,5) × 10, constants sur l'horizon ; garde les appels."""
    def __init__(self):
        self.appels = []

    def run(self, _, entrees):
        ctx, fc = entrees["context"], entrees["future_covariates"]
        self.appels.append((ctx.shape, fc.shape))
        base = ctx[:, -1][:, None, None]
        pente = (np.asarray(NIV)[None, :, None] - 0.5) * 10
        return [np.broadcast_to(base + pente, (ctx.shape[0], len(NIV), fc.shape[1])).astype(np.float32).copy()]


def port():
    p = c3.Chronos3Onnx.__new__(c3.Chronos3Onnx)
    p.session, p.niveaux = FausseSession(), np.asarray(NIV)
    return p


def test_surechantillonnage_et_miroir():
    p = port()
    x = np.linspace(100.5, 120.5, 512)
    q = p.predict(x, 7)
    (cs, fs), = p.session.appels
    assert cs == (2, 2048) and fs == (2, 32)            # contexte répété 4 fois ; 28 pas → 2 patchs de 16
    # passage direct : 120,5 + (−4, 0, +4) ; miroir : −(−120,5 + (−4, 0, +4)) retourné → même chose : moyenne identique
    assert np.allclose(q[:, 0], [116.5, 120.5, 124.5]) and q.shape == (3, 7)


def test_pas_de_surechantillonnage_si_horizon_trop_long():
    p = port()
    p.predict(np.linspace(100.5, 120.5, 512), 300)      # 4 × 300 > 64 × 16
    (cs, fs), = p.session.appels
    assert cs == (2, 512) and fs == (2, 304)


def test_entiers_arrondis_et_plancher_zero():
    p = port()
    x = np.arange(1, 513, dtype=float)                  # entiers positifs → arrondi, coupure à 0
    q = p.predict(x, 3)
    assert np.allclose(q, np.round(q)) and (q >= 0).all()


def test_serie_vide_et_trop_longue():
    p = port()
    assert np.allclose(p.predict(np.full(512, np.nan), 5), 0)
    with pytest.raises(ValueError):
        p.predict(np.linspace(1.5, 2.5, 512), 2000)
