import math

import numpy as np

import micro_boursieres as mb


def test_mesure_cible_direction_agitation():
    s = [("2024-01-01", 100.0), ("2024-01-05", 110.0), ("2024-01-08", 99.0), ("2024-01-12", 121.0)]
    m = mb.mesure_cible(s, "semaine", "NASDAQCOM")
    (k,) = m["direction"]
    assert math.isclose(m["direction"][k], math.log(121 / 110))
    assert m["agitation"][k] == abs(m["direction"][k])
    t = mb.mesure_cible([("2024-01-05", 4.0), ("2024-01-12", 4.25)], "semaine", "DGS10")
    assert list(t["direction"].values()) == [0.25]


def test_couples_decalage():
    src = {f"2020-S{i:02d}": float(i * i) for i in range(1, 10)}
    cib = {f"2020-S{i:02d}": float(i) for i in range(1, 10)}
    C = mb.couples(src, cib, 2)
    # variation de la source en S02 (= 4 − 1) associée à la cible en S04
    assert C[0][1] == 3.0 and C[0][2] == 4.0
    assert all(c[0] == "2020" for c in C)


def test_lot_trouve_un_lien_retarde_et_ignore_le_bruit():
    rng = np.random.default_rng(1)
    sem = [f"{a}-S{w:02d}" for a in range(2010, 2027) for w in range(1, 53)]
    x = np.cumsum(rng.normal(size=len(sem)))
    dx = np.diff(x)
    y = np.r_[np.zeros(3), dx[:-2] * 0.8 + rng.normal(scale=0.5, size=len(dx) - 2)]   # cible en S(t) = variation de la source 3 semaines avant
    src = dict(zip(sem, x))
    cib = dict(zip(sem[1:], y[: len(sem) - 1]))
    bruit = dict(zip(sem, np.cumsum(rng.normal(size=len(sem)))))
    H = [{"pas": "semaine", "_src": src, "_cib": cib}, {"pas": "semaine", "_src": bruit, "_cib": cib}]
    mb.tester_lot(H)
    assert H[0]["couleur"] == "vert" and H[0]["k"] == 3 and H[0]["sens"] == "+"
    assert H[1]["couleur"] == "rouge"


def test_coupure_propre_si_serie_recente():
    rng = np.random.default_rng(2)
    sem = [f"{a}-S{w:02d}" for a in range(2023, 2027) for w in range(1, 53)]
    x = np.cumsum(rng.normal(size=len(sem)))
    dx = np.diff(x)
    y = np.r_[0.0, dx[:-1] * 0.9 + rng.normal(scale=0.4, size=len(dx) - 1)]
    H = [{"pas": "semaine", "_src": dict(zip(sem, x)), "_cib": dict(zip(sem[1:], y))}]
    mb.tester_lot(H)
    assert H[0]["coupure"] and H[0]["couleur"] == "vert" and H[0]["raison"] == "coupure propre"
