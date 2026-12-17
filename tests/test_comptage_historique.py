"""Banc du comptage par l'historique (preenregistrements/comptage-historique.md)."""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))
import comptage_historique as ch  # noqa: E402


def test_bornes_et_cdf():
    assert ch.bornes([2, 4, 6], True) == (0, 8)
    assert ch.bornes([5, 5], True) == (4, 6)
    assert ch.bornes([24.0, 24.0], False, 24.0) == (21.6, 24.0)
    F, Fg = ch.cdf([1, 2, 3, 4], True)
    assert F(-1) == 0 and abs(F(100) - 1) < 1e-12 and F(2) > F(1)


def test_rang_uniforme_sur_un_processus_stable():
    rng = random.Random(3)

    def poisson(l):
        k, p, s, u = 0, math.exp(-l), math.exp(-l), rng.random()
        while u > s:
            k += 1
            p *= l / k
            s += p
        return k
    vals = [poisson(6) for _ in range(4000)]
    us = [ch.rang(vals[i - 20:i], vals[i], True, rng) for i in range(20, 4000)]
    c80 = sum(0.1 <= u <= 0.9 for u in us) / len(us)
    assert 0.74 < c80 < 0.88


def test_questions_quotidiennes_sans_regard_vers_l_avant():
    V = {f"2019-01-{d:02d}": float(d) for d in range(1, 31)}
    s = {"pas": "jour", "entier": True, "valeurs": V}
    Q = ch.questions(s, ["2019-01-25"])
    passe, y, q, jy, fen = Q[0]
    assert fen[-1] == "2019-01-24" and jy == "2019-01-25" and y == 25.0 and passe[-1] == 24.0 and len(passe) == 20


def test_heures_groupees_a_24_ne_sortent_pas_toujours():
    rng = random.Random(1)
    us = [ch.rang([24.0] * 20, 24.0, False, rng, 24.0) for _ in range(2000)]
    assert 0.7 < sum(0.1 <= u <= 0.9 for u in us) / 2000 < 0.9
