"""Candidats contre VIEWS (preenregistrements/views-candidats.md)."""
import numpy as np

import banc_views_candidats as bc2


def test_variables_candidats():
    n, T = 3, 30
    M = {k: np.zeros((n, T)) for k in ("tot", "sb", "ns", "os", "Ntot", "Nsb")}
    M["sb"][0, 29] = 30.0
    M["tot"][0, 29] = 40.0
    M["ns"][0, 29] = 10.0
    c1, c3 = bc2.lignes_candidats(M, 29)
    assert c1.shape == (3, 11) and c3.shape == (3, 16)
    assert abs(c1[0, 0] - np.log1p(30)) < 1e-9 and abs(c1[0, 9] - np.log1p(40)) < 1e-9 and abs(c3[0, 11] - np.log1p(10)) < 1e-9


def test_intervalle_bonferroni_plus_large():
    import banc_views as bv
    d = {f"P{i}": [(-1) ** i * 0.01 * (i % 5)] for i in range(40)}
    _, lo95, hi95 = bv.intervalle(d)
    _, lo98, hi98 = bc2.intervalle(d)
    assert lo98 <= lo95 and hi98 >= hi95


def test_calibration():
    C = bc2.calibration([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9], n=2)
    assert len(C) == 2 and C[0]["observe"] == 0.0 and C[1]["observe"] == 1.0
