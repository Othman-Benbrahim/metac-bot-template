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


class SessionExigeante:
    """Comme le réseau exporté : refuse un contexte dont la longueur n'est pas un multiple de 16 ; sortie qui varie
    le long de l'horizon (pas t → t), pour vérifier l'ordre moyenne par groupe de 4 puis négation."""
    def __init__(self):
        self.longueurs = []

    def run(self, _, entrees):
        ctx, fc = entrees["context"], entrees["future_covariates"]
        assert ctx.shape[1] % 16 == 0
        self.longueurs.append(ctx.shape[1])
        H = fc.shape[1]
        derniere = np.nan_to_num(ctx[:, -1])[:, None, None]
        pas = np.arange(H, dtype=np.float32)[None, None, :]
        pente = (np.asarray(NIV, dtype=np.float32)[None, :, None] - 0.5) * 10
        return [(derniere + pas + pente).astype(np.float32)]


def port_exigeant():
    p = c3.Chronos3Onnx.__new__(c3.Chronos3Onnx)
    p.session, p.niveaux = SessionExigeante(), np.asarray(NIV)
    return p


def test_longueurs_non_multiples_remplies_a_gauche():
    for n in (501, 513, 1023, 1025, 1500):
        p = port_exigeant()
        p.predict(np.linspace(100.5, 120.5, n), 7)
        assert p.session.longueurs[0] % 16 == 0


def test_moyenne_par_quatre_et_miroir():
    p = port_exigeant()
    x = np.linspace(100.5, 120.5, 512)
    q = p.predict(x, 3)
    # direct : pas suréchantillonnés 0..11, moyenne par 4 → 1,5 ; 5,5 ; 9,5 au-dessus de 120,5
    # miroir : −(−120,5 + t + pente) → 120,5 − t ; moyenne des deux → 120,5 + pente (pente retournée identique)
    assert np.allclose(q[1], [120.5, 120.5, 120.5])
    p2 = port_exigeant()
    x0 = np.concatenate([[0.0], np.linspace(100.5, 120.5, 511)])   # minimum exactement 0 → pas de miroir
    q0 = p2.predict(x0, 3)
    assert np.allclose(q0[1], [122.0, 126.0, 130.0])


def test_signe_mixte_sans_coupure():
    p = port_exigeant()
    x = np.concatenate([np.linspace(5.5, -0.5, 511), [-20.5]])   # dernière valeur négative → sorties négatives
    q = p.predict(x, 2)
    assert (q < 0).all()                                          # pas de coupure à 0 : la série n'est pas positive
    p2 = port_exigeant()
    q2 = p2.predict(np.concatenate([np.linspace(5.5, 0.5, 511), [0.25]]), 2)
    assert (q2 >= 0).all() and q2.min() == 0                      # série positive : coupure à 0
