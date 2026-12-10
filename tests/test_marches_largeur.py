import math
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))
import marches_largeur as ml  # noqa: E402


def test_date_et_touche_loi_normale():
    p_haut = ml.prob("date", 0.05, 0.0, 0.1, stats.norm.cdf)
    p_bas = ml.prob("date", -0.05, 0.0, 0.1, stats.norm.cdf)
    assert abs(p_haut - p_bas) < 1e-12 and abs(p_haut - (1 - stats.norm.cdf(0.5))) < 1e-12
    t = ml.prob("touche", 0.05, 0.0, 0.1, stats.norm.cdf)
    assert abs(t - 2 * p_haut) < 1e-12


def test_derive_quasi_nulle_rejoint_la_reflexion():
    a = ml.prob("touche", 0.1, 1e-9, 0.2, stats.norm.cdf)
    b = ml.prob("touche", 0.1, 0.0, 0.2, stats.norm.cdf)
    assert abs(a - b) < 1e-6
    assert ml.prob("touche", 0.1, 0.05, 0.2, stats.norm.cdf) > b > ml.prob("touche", 0.1, -0.05, 0.2, stats.norm.cdf)


def test_student_a_variance_un_queues_plus_epaisses():
    c = lambda z: ml.t_unitaire_cdf(z, 4.0)  # noqa: E731
    assert ml.prob("date", 0.3, 0.0, 0.1, c) > ml.prob("date", 0.3, 0.0, 0.1, stats.norm.cdf)


def test_garch_horizon_et_ajustement():
    th = (1e-6, 0.1, 0.85)
    vb = th[0] / (1 - 0.95)
    assert abs(ml.garch_horizon(vb, th, 10) - 10 * vb) < 1e-15
    assert ml.garch_horizon(4 * vb, th, 10) > 10 * vb
    rng = np.random.default_rng(1)
    w, a, b = 2e-6, 0.08, 0.9
    h, r = w / (1 - a - b), []
    for _ in range(3000):
        x = rng.normal() * math.sqrt(h)
        r.append(x)
        h = w + a * x * x + b * h
    w2, a2, b2 = ml.garch_ajuster(np.array(r))
    assert 0.8 < a2 + b2 < 1 and a2 > 0.02


def test_nu_retrouve_des_queues_epaisses():
    rng = np.random.default_rng(2)
    z = rng.standard_t(4, 20000) / math.sqrt(2)
    assert 3 < ml.nu_ajuster(z) < 6
    assert ml.nu_ajuster(rng.normal(size=20000)) > 20


def test_holm():
    assert ml.holm({"a": 0.01, "b": 0.04, "c": 0.5}) == {"a": 0.03, "b": 0.08, "c": 0.5}


def test_bootstrap_signe():
    qs = [{"mois": f"2023-{m:02d}", "y": 1, "p": {"B0": 0.5, "V1": 0.7}} for m in range(1, 13) for _ in range(3)]
    r = ml.bootstrap(qs, "V1")
    assert r["delta"] < 0 and r["ic"][1] < 0 and r["p"] == 0.0


def test_brique_seuils_student_branchee():
    import seuils_prix as sp
    assert sp.nu_seuil("SP500", 30 / 365) == 6.4 and sp.nu_seuil("SP500", 100 / 365) == 5.4
    assert sp.nu_seuil("SP500", 200 / 365) is None
    assert sp.nu_seuil("NVDA", 30 / 365) is None
    # même calcul que le banc (V2) : queues plus épaisses loin du seuil, symétrie conservée
    n = sp.p_a_la_date(100, 130, 0.3, 30 / 365)
    s = sp.p_a_la_date(100, 130, 0.3, 30 / 365, nu=4.0)
    assert s > n
    p_bas = sp.p_a_la_date(100, 100 / 1.1, 0.3, 30 / 365, au_dessus=False, nu=5.0)
    p_haut = sp.p_a_la_date(100, 110, 0.3, 30 / 365, au_dessus=True, nu=5.0)
    assert abs(p_bas - p_haut) < 1e-12
    z = -0.4
    assert abs(sp.repartition(z, 6.4) - ml.t_unitaire_cdf(z, 6.4)) < 1e-12
